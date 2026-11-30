from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import re
import secrets
import os
from typing import Any
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Header, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import case, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .database import DATABASE_URL, build_engine, get_session, initialize_database, make_session_factory
from .models import (
    Action,
    AuditEvent,
    AuthSession,
    LoginThrottle,
    Business,
    BusinessMembership,
    Category,
    Customer,
    Draft,
    Payment,
    PaymentAllocation,
    PaymentReversal,
    Product,
    StockMovement,
    Supplier,
    Store,
    Transaction,
    TransactionItem,
    TransactionReversal,
    User,
    Unit,
)
from .schemas import (
    ActionApprove,
    ActionCancel,
    ActionConfirm,
    ActionPropose,
    DraftCancel,
    DraftConfirm,
    DraftCreate,
    DraftPatch,
    CustomerCreate,
    CustomerPatch,
    SupplierCreate,
    SupplierPatch,
    ProductCreate,
    ProductPatch,
    InterpretRequest,
    RegisterRequest,
    LoginRequest,
    BusinessPatch,
    MembershipCreate,
    CategoryCreate,
    CategoryPatch,
    UnitCreate,
    UnitPatch,
    StoreCreate,
    StorePatch,
)
from .services import (
    DomainError,
    _allocation_totals,
    _payment_allocated,
    _stock_balances,
    _transaction_allocated,
    approve_action,
    audit,
    confirm_action,
    confirm_draft,
    create_draft,
    dashboard_summary,
    edit_draft,
    interpret,
    propose_action,
)

logger = logging.getLogger("orbit.api")


def create_app(database_url: str | None = None) -> FastAPI:
    engine = build_engine(database_url or DATABASE_URL)
    if database_url is None and engine.dialect.name != "postgresql":
        raise RuntimeError("ORBIT requires PostgreSQL at runtime; SQLite is supported only through explicit test database injection.")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        initialize_database(engine)
        yield
        engine.dispose()

    app = FastAPI(title="ORBIT API", version="0.1.0", lifespan=lifespan)
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    session_cookie = "orbit_session"
    csrf_cookie = "orbit_csrf"
    secure_cookies = os.getenv("ORBIT_COOKIE_SECURE", "").lower() in ("1", "true", "yes") or (
        os.getenv("ORBIT_ENV", "development").lower() == "production"
    ) or os.getenv("VERCEL", "").lower() in ("1", "true", "yes")
    login_window_seconds = 15 * 60
    login_failure_limit = 5

    def set_auth_cookies(response: Response, token: str, request: Request) -> None:
        common = {"samesite": "lax", "secure": secure_cookies, "path": "/"}
        response.set_cookie(session_cookie, token, httponly=True,
                            max_age=30 * 24 * 60 * 60, **common)
        csrf = request.cookies.get(csrf_cookie) or secrets.token_urlsafe(32)
        response.set_cookie(csrf_cookie, csrf, httponly=False,
                            max_age=30 * 24 * 60 * 60, **common)

    @app.middleware("http")
    async def protect_cookie_mutations(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            fetch_site = request.headers.get("sec-fetch-site", "").lower()
            if fetch_site == "cross-site":
                return JSONResponse(status_code=403, content={"error": {
                    "code": "CROSS_SITE_REQUEST", "message": "Cross-site request rejected.",
                }})
            if origin:
                parsed_origin = urlsplit(origin)
                if (not parsed_origin.hostname
                        or parsed_origin.netloc.casefold() != request.url.netloc.casefold()):
                    return JSONResponse(status_code=403, content={"error": {
                        "code": "CROSS_SITE_REQUEST", "message": "Cross-site request rejected.",
                    }})
            if request.cookies.get(session_cookie):
                cookie_token = request.cookies.get(csrf_cookie, "")
                header_token = request.headers.get("x-csrf-token", "")
                if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
                    return JSONResponse(status_code=403, content={"error": {
                        "code": "CSRF_FAILED", "message": "Refresh the page and try again.",
                    }})
        return await call_next(request)

    def login_throttle_key(email: str) -> str:
        return hashlib.sha256(email.encode("utf-8")).hexdigest()

    def check_login_throttle(email: str, session: Session) -> bool:
        row = session.get(LoginThrottle, login_throttle_key(email))
        if row is None or row.blocked_until is None:
            return False
        blocked_until = row.blocked_until
        if blocked_until.tzinfo is None:
            blocked_until = blocked_until.replace(tzinfo=timezone.utc)
        return blocked_until > datetime.now(timezone.utc)

    def record_login_failure(email: str, session: Session) -> None:
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(seconds=login_window_seconds)
        key = login_throttle_key(email)
        failure_count = case(
            (LoginThrottle.window_started_at <= cutoff, 1),
            else_=LoginThrottle.failure_count + 1,
        )
        window_started = case(
            (LoginThrottle.window_started_at <= cutoff, now),
            else_=LoginThrottle.window_started_at,
        )
        blocked_until = case(
            (LoginThrottle.window_started_at <= cutoff, None),
            (LoginThrottle.failure_count + 1 >= login_failure_limit,
             now + timedelta(seconds=login_window_seconds)),
            else_=None,
        )
        insert = postgresql_insert if session.bind.dialect.name == "postgresql" else sqlite_insert
        statement = insert(LoginThrottle).values(
            email_key=key, window_started_at=now, failure_count=1, blocked_until=None,
        ).on_conflict_do_update(
            index_elements=[LoginThrottle.email_key],
            set_={"failure_count": failure_count, "window_started_at": window_started,
                  "blocked_until": blocked_until},
        )
        session.execute(statement)
        session.commit()

    def clear_login_failures(email: str, session: Session) -> None:
        row = session.get(LoginThrottle, login_throttle_key(email))
        if row is not None:
            session.delete(row)
            session.commit()

    def require_permission(membership: BusinessMembership, permission: str) -> None:
        if membership.role == "OWNER":
            return
        legacy_transaction_write = permission == "transactions:create" and "write" in membership.permissions
        if permission not in membership.permissions and not legacy_transaction_write:
            raise DomainError(403, "PERMISSION_DENIED", "Your business role cannot perform this operation.")

    def password_hash(password: str, salt: str) -> str:
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), 240_000
        ).hex()

    def create_session(session: Session, user_id: str) -> tuple[str, AuthSession]:
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        expires = datetime.now(timezone.utc) + timedelta(days=30)
        row = AuthSession(token_hash=token_hash, user_id=user_id, expires_at=expires)
        session.add(row)
        session.flush()
        return token, row

    def current_context(request: Request, session: Session) -> tuple[User, Business, BusinessMembership]:
        token = request.cookies.get(session_cookie)
        if not token:
            raise DomainError(401, "AUTH_REQUIRED", "Sign in required.")
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        auth_session = session.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash))
        if auth_session is None:
            raise DomainError(401, "AUTH_REQUIRED", "Sign in required.")
        expires = auth_session.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires <= datetime.now(timezone.utc):
            session.delete(auth_session)
            raise DomainError(401, "SESSION_EXPIRED", "Sign in again.")
        user = session.get(User, auth_session.user_id)
        if user is None:
            raise DomainError(401, "AUTH_REQUIRED", "Sign in required.")
        business_id = request.headers.get("X-ORBIT-Business")
        memberships = list(session.scalars(
            select(BusinessMembership).where(BusinessMembership.user_id == user.id)
        ))
        if business_id:
            membership = next((row for row in memberships if row.business_id == business_id), None)
        elif len(memberships) == 1:
            membership = memberships[0]
        else:
            if len(memberships) > 1:
                raise DomainError(
                    409, "BUSINESS_SELECTION_REQUIRED",
                    "Choose a business before accessing business data.",
                )
            membership = None
        if membership is None:
            raise DomainError(403, "BUSINESS_MEMBERSHIP_REQUIRED", "You do not belong to this business.")
        business = session.get(Business, membership.business_id)
        if business is None:
            raise DomainError(403, "BUSINESS_NOT_FOUND", "Business not found.")
        require_permission(membership, "read")
        return user, business, membership

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            }},
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_error_handler(_request: Request, exc: RequestValidationError):
        details = [{
            "field": ".".join(str(part) for part in error["loc"] if part not in ("body", "query", "path")),
            "reason": error["msg"],
        } for error in exc.errors()]
        return JSONResponse(
            status_code=422,
            content={"error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed.",
                "details": details,
            }},
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception):
        # Record enough to locate the failing endpoint without logging request
        # bodies, credentials, names, amounts, SQL parameters, or stack values.
        diagnostic = exc
        while getattr(diagnostic, "exceptions", None):
            diagnostic = diagnostic.exceptions[0]
        logger.error(
            "Unhandled API failure method=%s path=%s exception_type=%s",
            request.method, request.url.path, type(diagnostic).__name__,
        )
        return JSONResponse(
            status_code=500,
            content={"error": {
                "code": "INTERNAL_ERROR",
                "message": "The request failed. Review the current record state before retrying.",
                "details": [],
            }},
        )

    @app.post("/api/auth/register", status_code=201)
    def register(payload: RegisterRequest, request: Request, response: Response, session: Session = Depends(get_session)):
        email = payload.email.strip().casefold()
        if session.scalar(select(User).where(User.email == email)):
            raise DomainError(409, "USER_EXISTS", "An account with this email already exists.")
        salt = secrets.token_hex(16)
        user = User(email=email, password_hash=password_hash(payload.password, salt),
                    password_salt=salt)
        business = Business(
            name=payload.business_name.strip(),
            business_type=payload.business_type.strip(),
            interface_language=payload.interface_language,
            spoken_languages=payload.spoken_languages,
            preferences=payload.preferences,
        )
        session.add_all([user, business])
        session.flush()
        membership = BusinessMembership(
            business_id=business.id, user_id=user.id, role="OWNER",
            permissions=["*"],
        )
        session.add(membership)
        token, auth_session = create_session(session, user.id)
        session.commit()
        set_auth_cookies(response, token, request)
        return {
            "user": {"id": user.id, "email": user.email},
            "business": {
                "id": business.id, "name": business.name,
                "business_type": business.business_type,
                "interface_language": business.interface_language,
                "spoken_languages": business.spoken_languages,
                "preferences": business.preferences,
            },
        }

    @app.post("/api/auth/login")
    def login(payload: LoginRequest, request: Request, response: Response, session: Session = Depends(get_session)):
        email = payload.email.strip().casefold()
        if check_login_throttle(email, session):
            return JSONResponse(status_code=429, headers={"Retry-After": str(login_window_seconds)}, content={
                "error": {"code": "LOGIN_RATE_LIMITED", "message": "Too many sign-in attempts. Try again later."}
            })
        user = session.scalar(select(User).where(User.email == email))
        if user is None:
            password_hash(payload.password, "orbit-invalid-login-salt")
            record_login_failure(email, session)
            raise DomainError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")
        candidate = password_hash(payload.password, user.password_salt)
        if not hmac.compare_digest(candidate, user.password_hash):
            record_login_failure(email, session)
            raise DomainError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")
        clear_login_failures(email, session)
        token, auth_session = create_session(session, user.id)
        session.commit()
        set_auth_cookies(response, token, request)
        memberships = list(session.scalars(
            select(BusinessMembership).where(BusinessMembership.user_id == user.id)
        ))
        return {"user": {"id": user.id, "email": user.email},
                "memberships": [{
                    "business_id": row.business_id,
                    "business_name": session.get(Business, row.business_id).name,
                    "role": row.role,
                }
                                for row in memberships]}

    @app.post("/api/auth/logout")
    def logout(request: Request, response: Response, session: Session = Depends(get_session)):
        token = request.cookies.get(session_cookie)
        if token:
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            auth_session = session.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash))
            if auth_session:
                session.delete(auth_session)
                session.commit()
        response.delete_cookie(session_cookie, path="/", secure=secure_cookies, httponly=True, samesite="lax")
        response.delete_cookie(csrf_cookie, path="/", secure=secure_cookies, httponly=False, samesite="lax")
        return {"status": "logged_out"}

    @app.get("/api/auth/me")
    def auth_me(request: Request, session: Session = Depends(get_session)):
        user, business, membership = current_context(request, session)
        return {
            "user": {"id": user.id, "email": user.email},
            "business": {
                "id": business.id, "name": business.name,
                "business_type": business.business_type,
                "interface_language": business.interface_language,
                "spoken_languages": business.spoken_languages,
                "preferences": business.preferences,
            },
            "membership": {"role": membership.role, "permissions": membership.permissions},
        }

    @app.patch("/api/business")
    def update_business(payload: BusinessPatch, request: Request, session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        if membership.role != "OWNER":
            raise DomainError(403, "OWNER_REQUIRED", "Only a business owner can change setup.")
        values = payload.model_dump(exclude_none=True)
        before = {
            "name": business.name, "business_type": business.business_type,
            "interface_language": business.interface_language,
            "spoken_languages": business.spoken_languages,
            "preferences": business.preferences,
        }
        for key, value in values.items():
            setattr(business, key, value)
        audit(session, "BUSINESS_UPDATED", "business", business.id, before=before,
              after={key: getattr(business, key) for key in before},
              business_id=business.id)
        session.commit()
        return {
            "id": business.id, "name": business.name,
            "business_type": business.business_type,
            "interface_language": business.interface_language,
            "spoken_languages": business.spoken_languages,
            "preferences": business.preferences,
        }

    @app.get("/api/business/memberships")
    def memberships(request: Request, session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        if membership.role != "OWNER":
            raise DomainError(403, "OWNER_REQUIRED", "Only a business owner can view memberships.")
        rows = list(session.scalars(
            select(BusinessMembership).where(BusinessMembership.business_id == business.id)
        ))
        result = []
        for row in rows:
            user = session.get(User, row.user_id)
            if user:
                result.append({"id": row.id, "email": user.email, "role": row.role,
                               "permissions": row.permissions})
        return {"items": result}

    @app.post("/api/business/memberships", status_code=201)
    def add_membership(payload: MembershipCreate, request: Request, session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        if membership.role != "OWNER":
            raise DomainError(403, "OWNER_REQUIRED", "Only a business owner can add staff.")
        email = payload.email.strip().casefold()
        user = session.scalar(select(User).where(User.email == email))
        if user is None:
            raise DomainError(404, "STAFF_ACCOUNT_NOT_FOUND",
                              "The staff member must register a local account first.")
        existing = session.scalar(select(BusinessMembership).where(
            BusinessMembership.business_id == business.id,
            BusinessMembership.user_id == user.id,
        ))
        if existing:
            raise DomainError(409, "MEMBERSHIP_EXISTS", "This account is already a member.")
        row = BusinessMembership(
            business_id=business.id, user_id=user.id, role=payload.role,
            permissions=["read", "transactions:create"] if payload.role == "STAFF" else ["*"],
        )
        session.add(row)
        session.flush()
        audit(session, "MEMBERSHIP_CREATED", "business_membership", row.id,
              after={"business_id": business.id, "user_id": user.id, "role": row.role},
              business_id=business.id)
        session.commit()
        return {"id": row.id, "email": user.email, "role": row.role, "permissions": row.permissions}

    @app.get("/api/health")
    def health(session: Session = Depends(get_session)):
        try:
            session.execute(select(1))
        except SQLAlchemyError as exc:
            raise DomainError(503, "DATABASE_UNAVAILABLE", "Database is not ready.") from exc
        return {"status": "ok", "database": "ok"}

    @app.get("/api/dashboard/summary")
    def summary(request: Request, session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        return dashboard_summary(session, business.id)

    @app.get("/api/customers")
    def customers(request: Request, session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        return {"items": [{"id": item.id, "name": item.name}
                          for item in session.scalars(
                              select(Customer).where(Customer.business_id == business.id).order_by(Customer.name)
                          )]}

    @app.get("/api/suppliers")
    def suppliers(request: Request, session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        return {"items": [{"id": item.id, "name": item.name}
                          for item in session.scalars(
                              select(Supplier).where(Supplier.business_id == business.id).order_by(Supplier.name)
                          )]}

    @app.get("/api/products")
    def products(request: Request, session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        balances = _stock_balances(session, business.id)
        movement_products = {
            movement.product_id for movement in session.scalars(
                select(StockMovement).where(StockMovement.business_id == business.id)
            )
        }
        return {"items": [
            {"id": item.id, "name": item.name, "unit_label": item.unit_label,
             "stock_milli": balances.get(item.id, 0),
             "has_stock_data": item.id in movement_products,
             "kind": item.kind}
            for item in session.scalars(
                select(Product).where(Product.business_id == business.id).order_by(Product.name)
            )
        ]}

    @app.post("/api/voice/interpret")
    def voice_interpret(payload: InterpretRequest, request: Request,
                        session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        return interpret(
            session, payload.transcript, business_id=business.id, language=payload.language,
        ) | {"recognition_locale": payload.locale}

    @app.get("/api/customers/search")
    def search_customers(request: Request, q: str = Query(default="", max_length=120),
                         session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        normalized = " ".join(q.casefold().split())
        rows = list(session.scalars(
            select(Customer).where(Customer.business_id == business.id).order_by(Customer.name)
        ))
        items = [row for row in rows if not normalized or normalized in " ".join(row.name.casefold().split())]
        return {"items": [{"id": row.id, "name": row.name} for row in items]}

    @app.post("/api/customers", status_code=201)
    def create_customer(payload: CustomerCreate, request: Request,
                        session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        name = payload.name.strip()
        for row in session.scalars(select(Customer).where(Customer.business_id == business.id)):
            if " ".join(row.name.casefold().split()) == " ".join(name.casefold().split()):
                raise DomainError(409, "DUPLICATE_CUSTOMER", "A customer with this name already exists.",
                                  [{"field": "name", "reason": "duplicate", "existing_id": row.id}])
        row = Customer(name=name, business_id=business.id)
        session.add(row)
        session.flush()
        audit(session, "ENTITY_CREATED", "customer", row.id, after={"name": row.name}, business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name}

    @app.patch("/api/customers/{customer_id}")
    def edit_customer(customer_id: str, payload: CustomerPatch, request: Request,
                      session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        row = session.get(Customer, customer_id)
        if row is None or row.business_id != business.id:
            raise DomainError(404, "CUSTOMER_NOT_FOUND", "Customer not found.")
        name = payload.name.strip()
        for other in session.scalars(select(Customer).where(Customer.business_id == business.id)):
            if other.id != row.id and " ".join(other.name.casefold().split()) == " ".join(name.casefold().split()):
                raise DomainError(409, "DUPLICATE_CUSTOMER", "A customer with this name already exists.")
        before = {"name": row.name}
        row.name = name
        audit(session, "ENTITY_EDITED", "customer", row.id, before=before, after={"name": name}, business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name}

    @app.post("/api/suppliers", status_code=201)
    def create_supplier(payload: SupplierCreate, request: Request,
                        session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        name = payload.name.strip()
        for row in session.scalars(select(Supplier).where(Supplier.business_id == business.id)):
            if " ".join(row.name.casefold().split()) == " ".join(name.casefold().split()):
                raise DomainError(409, "DUPLICATE_SUPPLIER", "A supplier with this name already exists.")
        row = Supplier(name=name, business_id=business.id)
        session.add(row)
        session.flush()
        audit(session, "ENTITY_CREATED", "supplier", row.id, after={"name": row.name}, business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name}

    @app.patch("/api/suppliers/{supplier_id}")
    def edit_supplier(supplier_id: str, payload: SupplierPatch, request: Request,
                      session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        row = session.get(Supplier, supplier_id)
        if row is None or row.business_id != business.id:
            raise DomainError(404, "SUPPLIER_NOT_FOUND", "Supplier not found.")
        name = payload.name.strip()
        for other in session.scalars(select(Supplier).where(Supplier.business_id == business.id)):
            if other.id != row.id and " ".join(other.name.casefold().split()) == " ".join(name.casefold().split()):
                raise DomainError(409, "DUPLICATE_SUPPLIER", "A supplier with this name already exists.")
        before = {"name": row.name}
        row.name = name
        audit(session, "ENTITY_EDITED", "supplier", row.id, before=before, after={"name": name}, business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name}

    @app.post("/api/products", status_code=201)
    def create_product(payload: ProductCreate, request: Request,
                       session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        name = payload.name.strip()
        unit = payload.unit_label.strip()
        for row in session.scalars(select(Product).where(Product.business_id == business.id)):
            if " ".join(row.name.casefold().split()) == " ".join(name.casefold().split()):
                raise DomainError(409, "DUPLICATE_PRODUCT", "A product or service with this name already exists.")
        row = Product(name=name, unit_label=unit, sku=payload.sku.strip() if payload.sku else None,
                      business_id=business.id, kind=payload.kind)
        session.add(row)
        session.flush()
        audit(session, "ENTITY_CREATED", "product", row.id,
              after={"name": row.name, "unit_label": row.unit_label, "sku": row.sku},
              business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name, "unit_label": row.unit_label,
                "stock_milli": 0, "has_stock_data": False, "kind": row.kind}

    @app.patch("/api/products/{product_id}")
    def edit_product(product_id: str, payload: ProductPatch, request: Request,
                     session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        row = session.get(Product, product_id)
        if row is None or row.business_id != business.id:
            raise DomainError(404, "PRODUCT_NOT_FOUND", "Product or service not found.")
        before = {"name": row.name, "unit_label": row.unit_label, "sku": row.sku, "kind": row.kind}
        name = payload.name.strip() if payload.name is not None else row.name
        unit = payload.unit_label.strip() if payload.unit_label is not None else row.unit_label
        sku = payload.sku.strip() if payload.sku is not None else row.sku
        kind = payload.kind if payload.kind is not None else row.kind
        for other in session.scalars(select(Product).where(Product.business_id == business.id)):
            if other.id != row.id and " ".join(other.name.casefold().split()) == " ".join(name.casefold().split()):
                raise DomainError(409, "DUPLICATE_PRODUCT", "A product or service with this name already exists.")
        row.name, row.unit_label, row.sku, row.kind = name, unit, sku or None, kind
        audit(session, "ENTITY_EDITED", "product", row.id, before=before,
              after={"name": row.name, "unit_label": row.unit_label, "sku": row.sku, "kind": row.kind},
              business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name, "unit_label": row.unit_label,
                "stock_milli": _stock_balances(session).get(row.id, 0),
                "has_stock_data": session.scalar(select(StockMovement.id).where(StockMovement.product_id == row.id).limit(1)) is not None,
                "kind": row.kind}

    @app.get("/api/categories")
    def categories(request: Request, session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        rows = session.scalars(select(Category).where(Category.business_id == business.id).order_by(Category.name))
        return {"items": [{"id": row.id, "name": row.name} for row in rows]}

    @app.post("/api/categories", status_code=201)
    def create_category(payload: CategoryCreate, request: Request, session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        name = payload.name.strip()
        for row in session.scalars(select(Category).where(Category.business_id == business.id)):
            if " ".join(row.name.casefold().split()) == " ".join(name.casefold().split()):
                raise DomainError(409, "DUPLICATE_CATEGORY", "A category with this name already exists.")
        row = Category(business_id=business.id, name=name)
        session.add(row)
        session.flush()
        audit(session, "ENTITY_CREATED", "category", row.id, after={"name": name}, business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name}

    @app.patch("/api/categories/{category_id}")
    def edit_category(category_id: str, payload: CategoryPatch, request: Request, session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        row = session.get(Category, category_id)
        if row is None or row.business_id != business.id:
            raise DomainError(404, "CATEGORY_NOT_FOUND", "Category not found.")
        name = payload.name.strip()
        for other in session.scalars(select(Category).where(Category.business_id == business.id)):
            if other.id != row.id and " ".join(other.name.casefold().split()) == " ".join(name.casefold().split()):
                raise DomainError(409, "DUPLICATE_CATEGORY", "A category with this name already exists.")
        before = {"name": row.name}
        row.name = name
        audit(session, "ENTITY_EDITED", "category", row.id, before=before, after={"name": name}, business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name}

    @app.get("/api/units")
    def units(request: Request, session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        rows = session.scalars(select(Unit).where(Unit.business_id == business.id).order_by(Unit.name))
        return {"items": [{"id": row.id, "name": row.name, "symbol": row.symbol} for row in rows]}

    @app.post("/api/units", status_code=201)
    def create_unit(payload: UnitCreate, request: Request, session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        name, symbol = payload.name.strip(), payload.symbol.strip()
        for row in session.scalars(select(Unit).where(Unit.business_id == business.id)):
            if " ".join(row.name.casefold().split()) == " ".join(name.casefold().split()):
                raise DomainError(409, "DUPLICATE_UNIT", "A unit with this name already exists.")
        row = Unit(business_id=business.id, name=name, symbol=symbol)
        session.add(row)
        session.flush()
        audit(session, "ENTITY_CREATED", "unit", row.id, after={"name": name, "symbol": symbol}, business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name, "symbol": row.symbol}

    @app.patch("/api/units/{unit_id}")
    def edit_unit(unit_id: str, payload: UnitPatch, request: Request, session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        row = session.get(Unit, unit_id)
        if row is None or row.business_id != business.id:
            raise DomainError(404, "UNIT_NOT_FOUND", "Unit not found.")
        name = payload.name.strip() if payload.name is not None else row.name
        symbol = payload.symbol.strip() if payload.symbol is not None else row.symbol
        before = {"name": row.name, "symbol": row.symbol}
        row.name, row.symbol = name, symbol
        audit(session, "ENTITY_EDITED", "unit", row.id, before=before, after={"name": name, "symbol": symbol}, business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name, "symbol": row.symbol}

    @app.get("/api/stores")
    def stores(request: Request, session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        rows = session.scalars(select(Store).where(Store.business_id == business.id).order_by(Store.name))
        return {"items": [{"id": row.id, "name": row.name, "address": row.address, "active": row.active} for row in rows]}

    @app.post("/api/stores", status_code=201)
    def create_store(payload: StoreCreate, request: Request, session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        name = payload.name.strip()
        for row in session.scalars(select(Store).where(Store.business_id == business.id)):
            if " ".join(row.name.casefold().split()) == " ".join(name.casefold().split()):
                raise DomainError(409, "DUPLICATE_STORE", "A store or branch with this name already exists.")
        row = Store(business_id=business.id, name=name, address=payload.address, active=payload.active)
        session.add(row)
        session.flush()
        audit(session, "ENTITY_CREATED", "store", row.id,
              after={"name": name, "address": row.address, "active": row.active},
              business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name, "address": row.address, "active": row.active}

    @app.patch("/api/stores/{store_id}")
    def edit_store(store_id: str, payload: StorePatch, request: Request, session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "entities:manage")
        row = session.get(Store, store_id)
        if row is None or row.business_id != business.id:
            raise DomainError(404, "STORE_NOT_FOUND", "Store or branch not found.")
        before = {"name": row.name, "address": row.address, "active": row.active}
        if payload.name is not None:
            row.name = payload.name.strip()
        if payload.address is not None:
            row.address = payload.address.strip() or None
        if payload.active is not None:
            row.active = payload.active
        audit(session, "ENTITY_EDITED", "store", row.id, before=before,
              after={"name": row.name, "address": row.address, "active": row.active},
              business_id=business.id)
        session.commit()
        return {"id": row.id, "name": row.name, "address": row.address, "active": row.active}

    @app.get("/api/drafts")
    def drafts_active(request: Request, session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "transactions:create")
        rows = session.scalars(
            select(Draft)
            .where(Draft.business_id == business.id, Draft.status.in_(("INCOMPLETE", "READY")))
            .order_by(Draft.created_at.desc())
        )
        return {"items": [_draft_json(draft) for draft in rows]}

    @app.post("/api/drafts", status_code=201)
    def drafts_create(payload: DraftCreate, request: Request,
                      session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "transactions:create")
        draft = create_draft(session, payload.intent, payload.fields, business.id)
        session.commit()
        return _draft_json(draft)

    @app.patch("/api/drafts/{draft_id}")
    def drafts_edit(draft_id: str, payload: DraftPatch, request: Request,
                    session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "transactions:create")
        draft = session.get(Draft, draft_id)
        if draft is None or draft.business_id != business.id:
            raise DomainError(404, "DRAFT_NOT_FOUND", "Draft not found.")
        draft = edit_draft(
            session, draft, payload.expected_version, payload.fields, business.id
        )
        session.commit()
        return _draft_json(draft)

    @app.post("/api/drafts/{draft_id}/confirm", status_code=201)
    def drafts_confirm(draft_id: str, payload: DraftConfirm, request: Request,
                       session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "transactions:create")
        draft = session.get(Draft, draft_id)
        if draft is None or draft.business_id != business.id:
            raise DomainError(404, "DRAFT_NOT_FOUND", "Draft not found.")
        result = confirm_draft(
            session, draft, payload.expected_version, payload.payload_hash, business.id
        )
        record_id = result["record_ids"][0]
        record = session.get(Transaction, record_id) or session.get(Payment, record_id)
        session.commit()
        return {
            "draft_id": draft.id,
            "status": draft.status,
            "record": _record_json(session, record),
            "audit_event_id": result["audit_event_id"],
        }

    @app.post("/api/drafts/{draft_id}/cancel")
    def drafts_cancel(draft_id: str, payload: DraftCancel, request: Request,
                      session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "transactions:create")
        draft = session.get(Draft, draft_id)
        if draft is None or draft.business_id != business.id:
            raise DomainError(404, "DRAFT_NOT_FOUND", "Draft not found.")
        if draft.status not in ("INCOMPLETE", "READY"):
            raise DomainError(409, "DRAFT_TERMINAL", "This draft is already terminal.")
        if draft.version != payload.expected_version:
            raise DomainError(409, "STALE_DRAFT", "The draft changed; reload it before cancelling.")
        before = {"status": draft.status, "version": draft.version}
        draft.status = "CANCELLED"
        event = audit(session, "DRAFT_CANCELLED", "draft", draft.id, before=before,
                      after={"status": "CANCELLED"}, business_id=business.id)
        session.commit()
        return {"id": draft.id, "status": draft.status, "audit_event_id": event.id}

    @app.get("/api/transactions")
    def transactions(
        request: Request,
        type: str | None = Query(default=None),
        from_date: date | None = Query(default=None),
        to_date: date | None = Query(default=None),
        session: Session = Depends(get_session),
    ):
        _user, business, _membership = current_context(request, session)
        query = select(Transaction).where(Transaction.business_id == business.id).order_by(Transaction.created_at.desc())
        if type:
            normalized_type = type.upper()
            if normalized_type not in ("SALE", "PURCHASE", "EXPENSE"):
                raise DomainError(422, "INVALID_TRANSACTION_TYPE", "Unsupported transaction type.")
            query = query.where(Transaction.type == normalized_type)
        if from_date:
            query = query.where(Transaction.business_date >= from_date)
        if to_date:
            query = query.where(Transaction.business_date <= to_date)
        if from_date and to_date and from_date > to_date:
            raise DomainError(422, "INVALID_DATE_RANGE", "from_date must not be after to_date.")
        values = list(session.scalars(query.limit(100)))
        return {"items": [_record_json(session, item) for item in values], "next_cursor": None}

    @app.get("/api/ledger")
    def ledger(
        request: Request,
        from_date: date | None = Query(default=None),
        to_date: date | None = Query(default=None),
        type: str | None = Query(default=None),
        customer_id: str | None = Query(default=None),
        supplier_id: str | None = Query(default=None),
        status: str | None = Query(default=None),
        min_paise: int | None = Query(default=None, ge=0),
        max_paise: int | None = Query(default=None, ge=0),
        q: str = Query(default="", max_length=120),
        limit: int = Query(default=100, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
        session: Session = Depends(get_session),
    ):
        """Unified, persisted transaction and payment register; all predicates are business-scoped."""
        _user, business, _membership = current_context(request, session)
        if from_date and to_date and from_date > to_date:
            raise DomainError(422, "INVALID_DATE_RANGE", "from_date must not be after to_date.")
        if min_paise is not None and max_paise is not None and min_paise > max_paise:
            raise DomainError(422, "INVALID_AMOUNT_RANGE", "min_paise must not exceed max_paise.")
        allowed = {"SALE", "PURCHASE", "EXPENSE", "CUSTOMER_RECEIPT", "SUPPLIER_PAYMENT"}
        selected = {part.strip().upper() for part in type.split(",")} if type else allowed
        if not selected or not selected <= allowed:
            raise DomainError(422, "INVALID_TRANSACTION_TYPE", "Unsupported ledger type.")
        if status and status.upper() not in {"PAID", "PARTIALLY_PAID", "UNPAID", "OVERDUE", "ADVANCE", "UNALLOCATED"}:
            raise DomainError(422, "INVALID_PAYMENT_STATUS", "Unsupported payment status.")
        term = " ".join(q.casefold().split())
        transactions_out: list[dict[str, Any]] = []
        payments_out: list[dict[str, Any]] = []
        if selected & {"SALE", "PURCHASE", "EXPENSE"} and status not in ("ADVANCE", "UNALLOCATED"):
            query = select(Transaction).where(
                Transaction.business_id == business.id,
                Transaction.type.in_(selected & {"SALE", "PURCHASE", "EXPENSE"}),
            )
            if from_date: query = query.where(Transaction.business_date >= from_date)
            if to_date: query = query.where(Transaction.business_date <= to_date)
            if customer_id: query = query.where(Transaction.customer_id == customer_id)
            if supplier_id: query = query.where(Transaction.supplier_id == supplier_id)
            rows = list(session.scalars(query.order_by(Transaction.business_date.desc(), Transaction.created_at.desc())))
            for row in rows:
                item = _record_json(session, row)
                outstanding = item["outstanding_paise"]
                paid = item["allocated_paise"]
                row_status = "PAID" if outstanding == 0 else ("PARTIALLY_PAID" if paid else "UNPAID")
                if status and status.upper() not in (row_status, "OVERDUE"):
                    continue
                if status and status.upper() == "OVERDUE":
                    continue  # There is no due-date field in the persisted model.
                amount = row.total_paise
                if min_paise is not None and amount < min_paise or max_paise is not None and amount > max_paise:
                    continue
                if term:
                    customer = session.get(Customer, row.customer_id) if row.customer_id else None
                    supplier = session.get(Supplier, row.supplier_id) if row.supplier_id else None
                    product_ids = [it["product_id"] for it in item["items"]]
                    product_names = list(session.scalars(select(Product.name).where(
                        Product.business_id == business.id, Product.id.in_(product_ids)
                    ))) if product_ids else []
                    content = " ".join([row.type, row.business_date.isoformat(), row.description or "",
                                         customer.name if customer else "", supplier.name if supplier else "",
                                         *product_names, row.id]).casefold()
                    if term not in content: continue
                item.update({"record_kind": "TRANSACTION", "amount_paise": amount,
                             "paid_paise": paid, "payment_status": row_status,
                             "reference": row.id})
                transactions_out.append(item)
        if selected & {"CUSTOMER_RECEIPT", "SUPPLIER_PAYMENT"} and status not in ("PAID", "PARTIALLY_PAID", "UNPAID", "OVERDUE"):
            query = select(Payment).where(
                Payment.business_id == business.id,
                Payment.type.in_(selected & {"CUSTOMER_RECEIPT", "SUPPLIER_PAYMENT"}),
            )
            if from_date: query = query.where(Payment.business_date >= from_date)
            if to_date: query = query.where(Payment.business_date <= to_date)
            if customer_id: query = query.where(Payment.customer_id == customer_id)
            if supplier_id: query = query.where(Payment.supplier_id == supplier_id)
            for row in session.scalars(query.order_by(Payment.business_date.desc(), Payment.created_at.desc())):
                allocated = _payment_allocated(session, row.id)
                unallocated = row.amount_paise - allocated
                row_status = row.unallocated_classification if unallocated else "PAID"
                if status and status.upper() != row_status: continue
                if min_paise is not None and row.amount_paise < min_paise or max_paise is not None and row.amount_paise > max_paise:
                    continue
                party = session.get(Customer, row.customer_id) if row.customer_id else session.get(Supplier, row.supplier_id)
                if term and term not in " ".join([row.type, row.business_date.isoformat(), row.id, party.name if party else ""]).casefold():
                    continue
                payments_out.append({"id": row.id, "record_kind": "PAYMENT", "type": row.type,
                    "customer_id": row.customer_id, "supplier_id": row.supplier_id,
                    "amount_paise": row.amount_paise, "paid_paise": allocated,
                    "outstanding_paise": unallocated, "allocated_paise": allocated,
                    "unallocated_paise": unallocated, "payment_status": row_status,
                    "unallocated_classification": row.unallocated_classification,
                    "business_date": row.business_date.isoformat(), "reversed": row.id in set(
                        session.scalars(select(PaymentReversal.payment_id).where(PaymentReversal.business_id == business.id))),
                    "reference": row.id, "method": row.method})
        records = sorted(transactions_out + payments_out,
                         key=lambda item: (item["business_date"], item["id"]), reverse=True)
        total = len(records)
        return {"items": records[offset:offset + limit], "total": total,
                "next_offset": offset + limit if offset + limit < total else None,
                "overdue_available": False,
                "status_note": "Overdue status requires a persisted due date; none is currently recorded."}

    @app.post("/api/business-assistant/query")
    def business_assistant_query(payload: dict[str, Any], request: Request,
                                 session: Session = Depends(get_session)):
        """Bounded read-only question router; never turns user text into SQL."""
        _user, business, _membership = current_context(request, session)
        question = payload.get("question")
        if not isinstance(question, str) or not question.strip() or len(question) > 500:
            raise DomainError(422, "INVALID_QUESTION", "Enter a question of up to 500 characters.")
        text = " ".join(question.casefold().split())
        if "unpaid expense" in text or "unpaid expenses" in text:
            return {"status": "NEEDS_CLARIFICATION", "answer": None,
                    "clarification": "Expense entries do not store a paid/unpaid status or supplier link, so I cannot calculate unpaid expenses from saved records.",
                    "records": [], "date_range": {"from": "ALL", "to": date.today().isoformat()}}
        supplier_names = list(session.scalars(select(Supplier.name).where(Supplier.business_id == business.id)))
        names_supplier = any(" ".join(name.casefold().split()) in text for name in supplier_names)
        supplier_balance = any(phrase in text for phrase in (
            "owe suppliers", "owe supplier", "supplier payable", "supplier payables",
            "how much do i owe", "how much do we owe",
        )) or names_supplier and bool(re.search(r"\b(?:owe|owes|owed|payable)\b", text))
        customer_balance = (any(phrase in text for phrase in (
            "owe me", "owes me", "receivable", "receivables", "customer outstanding",
        )) or (bool(re.search(r"\b(?:owe|owes|owed)\b", text)) and not supplier_balance))
        if supplier_balance or customer_balance:
            party_model = Supplier if supplier_balance else Customer
            party_field = Transaction.supplier_id if supplier_balance else Transaction.customer_id
            party_rows = list(session.scalars(select(party_model).where(party_model.business_id == business.id)))
            matched_party = next((party for party in party_rows
                                  if " ".join(party.name.casefold().split()) in text), None)
            if any(token in text for token in ("how much does", "how much is", "what does")) and matched_party is None:
                return {"status": "NEEDS_CLARIFICATION", "answer": None,
                        "clarification": "I could not match that name to a saved business contact. Check the name or ask for the total balance.",
                        "records": [], "date_range": {"from": "ALL", "to": date.today().isoformat()}}
            balance_type = "PURCHASE" if supplier_balance else "SALE"
            balance_query = select(Transaction).where(
                Transaction.business_id == business.id, Transaction.type == balance_type,
                ~Transaction.id.in_(select(TransactionReversal.transaction_id)),
            )
            if matched_party is not None:
                balance_query = balance_query.where(party_field == matched_party.id)
            balance_rows = list(session.scalars(balance_query.order_by(
                Transaction.business_date.desc(), Transaction.created_at.desc())))
            balance_records = []
            for row in balance_rows:
                data = _record_json(session, row)
                if data["outstanding_paise"] <= 0:
                    continue
                party_id = row.supplier_id if supplier_balance else row.customer_id
                party = matched_party or session.get(party_model, party_id)
                balance_records.append({
                    "id": row.id, "type": row.type, "business_date": row.business_date.isoformat(),
                    "amount_paise": data["outstanding_paise"], "original_amount_paise": row.total_paise,
                    "outstanding_paise": data["outstanding_paise"],
                    "customer_id": row.customer_id, "supplier_id": row.supplier_id,
                    "party_name": party.name if party else None,
                })
            metric = "supplier_payables" if supplier_balance else "customer_receivables"
            return {"status": "ANSWERED", "answer": {
                        "total_paise": sum(item["outstanding_paise"] for item in balance_records),
                        "record_count": len(balance_records), "metric": metric,
                    }, "date_range": {"from": "ALL", "to": date.today().isoformat()},
                    "methodology": "Sum of outstanding balances on active purchases/sales after recorded payment allocations. Reversed or fully settled records are excluded.",
                    "records": balance_records[:100], "truncated": len(balance_records) > 100,
                    "transaction_types": [balance_type]}
        if any(word in text for word in ("today", "\u0906\u091c", "\u0a86\u0a9c\u0ac7")):
            start = end = date.today()
        elif any(word in text for word in ("last month", "previous month", "\u092a\u093f\u091b\u0932\u0947 \u092e\u0939\u0940\u0928\u0947", "\u092a\u093f\u091b\u0932\u0947 \u092e\u093e\u0939", "\u0a97\u0aaf\u0abe \u0aae\u0ab9\u0abf\u0aa8\u0ac7", "\u0a97\u0aaf\u0abe \u0aae\u0ab9\u0abf\u0aa8\u0abe\u0aae\u0abe\u0a82")):
            first_this = date.today().replace(day=1)
            end = first_this - timedelta(days=1)
            start = end.replace(day=1)
        elif any(word in text for word in ("this week", "this month", "\u0907\u0938 \u092e\u0939\u0940\u0928\u0947", "\u0907\u0938 \u092e\u093e\u0939", "\u0907\u0938 \u0938\u092a\u094d\u0924\u093e\u0939", "\u0907\u0938 \u0939\u092b\u094d\u0924\u0947", "\u0906 \u092e\u0939\u0940\u0928\u0947", "\u0906 \u092e\u0939\u093f\u0928\u0947", "\u0a86 \u0aae\u0ab9\u0abf\u0aa8\u0ac7", "\u0a86 \u0aae\u0ab9\u0abf\u0aa8\u0abe\u0aae\u0abe\u0a82", "\u0a86 \u0a85\u0aa0\u0ab5\u0abe\u0aa1\u0abf\u0aaf\u0ac7")):
            start = date.today().replace(day=1) if any(w in text for w in ("month", "\u092e\u0939\u0940\u0928\u0947", "\u092e\u093e\u0939", "\u0aae\u0ab9\u0abf\u0aa8\u0ac7", "\u0aae\u0ab9\u0abf\u0aa8\u0abe\u0aae\u0abe\u0a82")) else date.today() - timedelta(days=date.today().weekday())
            end = date.today()
        else:
            start, end = date.today().replace(day=1), date.today()
        if any(w in text for w in ("purchase", "purchases", "\u0916\u0930\u0940\u0926", "\u0916\u0930\u0940\u0926\u093e\u0930\u0940", "\u0916\u0930\u0940\u0926\u0947\u0902", "\u0a96\u0ab0\u0ac0\u0aa6", "\u0a96\u0ab0\u0ac0\u0aa6\u0ac0", "\u0a96\u0ab0\u0ac0\u0aa6\u0ac0\u0aa8\u0ac1\u0a82")):
            types = ["PURCHASE"]
        elif any(w in text for w in ("expense", "spent", "spend", "\u0916\u0930\u094d\u091a", "\u0916\u0930\u094d\u091a\u093e", "\u0916\u0930\u094d\u091a \u0915\u093f\u092f\u093e", "\u0916\u0930\u094d\u091a \u0915\u093f\u090f", "\u0a96\u0ab0\u0acd\u0a9a", "\u0a96\u0ab0\u0acd\u0a9a \u0a95\u0ab0\u0acd\u0aaf\u0acb")):
            types = ["EXPENSE"]
        elif any(w in text for w in ("receipt", "received", "receive", "\u092e\u093f\u0932\u093e", "\u092e\u093f\u0932\u0947", "\u092e\u093f\u0932\u0940", "\u092a\u094d\u0930\u093e\u092a\u094d\u0924", "\u092a\u0948\u0938\u0947 \u0906\u090f", "\u0aae\u0ab3\u0acd\u0aaf\u0abe", "\u0aae\u0ab3\u0acd\u0aaf\u0ac1\u0a82", "\u0aaa\u0ac8\u0ab8\u0abe \u0a86\u0ab5\u0acd\u0aaf\u0abe")):
            types = ["CUSTOMER_RECEIPT"]
        elif any(w in text for w in ("supplier payment", "supplier payments", "paid to supplier", "\u0938\u092a\u094d\u0932\u093e\u092f\u0930 \u0915\u094b \u092d\u0941\u0917\u0924\u093e\u0928", "\u0938\u092a\u094d\u0932\u093e\u092f\u0930 \u0915\u094b \u092a\u0948\u0938\u0947 \u0926\u093f\u090f", "\u0938\u092a\u094d\u0932\u093e\u0908 \u0915\u094b \u092a\u0948\u0938\u0947 \u0926\u093f\u090f", "\u0ab8\u0aaa\u0acd\u0ab2\u0abe\u0aaf\u0ab0\u0aa8\u0ac7 \u0aaa\u0ac8\u0ab8\u0abe \u0a86\u0aaa\u0acd\u0aaf\u0abe", "\u0ab8\u0aaa\u0acd\u0ab2\u0abe\u0aaf\u0aa8\u0ac7 \u0aaa\u0ac8\u0ab8\u0abe \u0a86\u0aaa\u0acd\u0aaf\u0abe")):
            types = ["SUPPLIER_PAYMENT"]
        elif any(w in text for w in ("sale", "sales", "sell", "sold", "\u092c\u0947\u091a", "\u092c\u093f\u0915\u094d\u0930\u0940", "\u092c\u0947\u091a\u093e", "\u092c\u0947\u091a\u0940", "\u092c\u0947\u091a \u0926\u093f\u092f\u093e", "\u0ab5\u0ac7\u0a9a\u0abe\u0aa3", "\u0ab5\u0ac7\u0a9a\u0acd\u0aaf\u0ac1\u0a82", "\u0ab5\u0ac7\u0a9a\u0acd\u0aaf\u0ac1\u0a82 \u0aa6\u0ac0\u0aa7\u0ac1\u0a82")):
            types = ["SALE"]
        elif any(w in text for w in ("owe", "outstanding", "à¤¬à¤¾à¤•à¥€", "àª¬àª¾àª•à«€")):
            types = ["SALE", "PURCHASE"]
        else:
            return {"status": "NEEDS_CLARIFICATION", "answer": None,
                    "clarification": "Ask about sales, purchases, expenses, receipts, supplier payments, or outstanding balances.",
                    "records": [], "date_range": {"from": start.isoformat(), "to": end.isoformat()}}
        tx_query = select(Transaction).where(Transaction.business_id == business.id,
            Transaction.type.in_([t for t in types if t in {"SALE", "PURCHASE", "EXPENSE"}]),
            Transaction.business_date >= start, Transaction.business_date <= end)
        txs = list(session.scalars(tx_query)) if any(t in {"SALE", "PURCHASE", "EXPENSE"} for t in types) else []
        pays = list(session.scalars(select(Payment).where(Payment.business_id == business.id,
            Payment.type.in_([t for t in types if t in {"CUSTOMER_RECEIPT", "SUPPLIER_PAYMENT"}]),
            Payment.business_date >= start, Payment.business_date <= end))) if any(t in {"CUSTOMER_RECEIPT", "SUPPLIER_PAYMENT"} for t in types) else []
        records: list[dict[str, Any]] = []
        for row in txs:
            data = _record_json(session, row)
            if data["reversed"]: continue
            records.append({"id": row.id, "type": row.type, "business_date": row.business_date.isoformat(), "amount_paise": row.total_paise, "outstanding_paise": data["outstanding_paise"], "customer_id": row.customer_id, "supplier_id": row.supplier_id, "description": row.description})
        for row in pays:
            if row.id in set(session.scalars(select(PaymentReversal.payment_id).where(PaymentReversal.business_id == business.id))): continue
            records.append({"id": row.id, "type": row.type, "business_date": row.business_date.isoformat(), "amount_paise": row.amount_paise, "customer_id": row.customer_id, "supplier_id": row.supplier_id, "unallocated_classification": row.unallocated_classification})
        total_paise = sum(r["amount_paise"] for r in records)
        method = "Sum of persisted non-reversed records of the requested type; receipts are not counted as sales."
        return {"status": "ANSWERED", "answer": {"total_paise": total_paise, "record_count": len(records)},
                "date_range": {"from": start.isoformat(), "to": end.isoformat()},
                "methodology": method, "records": records[:100], "truncated": len(records) > 100,
                "transaction_types": types}

    @app.get("/api/transactions/{transaction_id}")
    def transaction_detail(transaction_id: str, request: Request,
                           session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        record = session.get(Transaction, transaction_id)
        if record is None or record.business_id != business.id:
            raise DomainError(404, "TRANSACTION_NOT_FOUND", "Transaction not found.")
        return _record_json(session, record)

    @app.get("/api/payments")
    def payments(request: Request, session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        reversed_ids = {row for row in session.scalars(select(PaymentReversal.payment_id))}
        values = list(session.scalars(
            select(Payment).where(Payment.business_id == business.id).order_by(Payment.created_at.desc()).limit(100)
        ))
        items = []
        for payment in values:
            allocated = _payment_allocated(session, payment.id)
            items.append({
                "id": payment.id,
                "type": payment.type,
                "customer_id": payment.customer_id,
                "supplier_id": payment.supplier_id,
                "amount_paise": payment.amount_paise,
                "version": payment.version,
                "allocated_paise": allocated,
                "unallocated_paise": payment.amount_paise - allocated,
                "unallocated_classification": payment.unallocated_classification,
                "business_date": payment.business_date.isoformat(),
                "reversed": payment.id in reversed_ids,
                "allocations": _active_payment_allocations(session, payment.id),
            })
        return {"items": items, "next_cursor": None}

    @app.post("/api/actions/propose", status_code=201)
    def actions_propose(payload: ActionPropose, request: Request,
                        session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "actions:manage")
        data = payload.model_dump(exclude_none=True)
        action = propose_action(session, data, business.id)
        session.commit()
        return _action_json(action)

    @app.post("/api/actions/{action_id}/confirm")
    def actions_confirm(action_id: str, payload: ActionConfirm, request: Request,
                        session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "actions:manage")
        action = session.get(Action, action_id)
        if action is None or action.business_id != business.id:
            raise DomainError(404, "ACTION_NOT_FOUND", "Action not found.")
        action = confirm_action(session, action, payload.model_dump())
        session.commit()
        return _action_json(action)

    @app.post("/api/actions/{action_id}/approve")
    def actions_approve(
        action_id: str,
        payload: ActionApprove,
        idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=80),
        request: Request = None,
        session: Session = Depends(get_session),
    ):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "actions:manage")
        try:
            action = session.get(Action, action_id)
            if action is None or action.business_id != business.id:
                raise DomainError(404, "ACTION_NOT_FOUND", "Action not found.")
            result = approve_action(
                session, action, payload.model_dump(), idempotency_key
            )
            session.commit()
            return result
        except DomainError as exc:
            if exc.code == "STALE_ACTION":
                session.rollback()
                action = session.get(Action, action_id)
                if action is not None and action.status not in ("APPLIED", "CANCELLED"):
                    action.status = "STALE"
                    audit(session, "ACTION_STALE", "action", action.id,
                          after={"expected_versions": action.target_versions},
                          approval_reference=action.id, business_id=business.id)
                    session.commit()
            raise

    @app.post("/api/actions/{action_id}/cancel")
    def actions_cancel(action_id: str, payload: ActionCancel, request: Request,
                       session: Session = Depends(get_session)):
        _user, business, membership = current_context(request, session)
        require_permission(membership, "actions:manage")
        action = session.get(Action, action_id)
        if action is None or action.business_id != business.id:
            raise DomainError(404, "ACTION_NOT_FOUND", "Action not found.")
        if action.status not in ("PROPOSED", "DESTRUCTIVE_CONFIRMED"):
            raise DomainError(409, "ACTION_TERMINAL", "This action is already terminal.")
        if action.payload_hash != payload.payload_hash:
            raise DomainError(409, "ACTION_HASH_MISMATCH", "Cancellation does not match the proposal.")
        action.status = "CANCELLED"
        event = audit(session, "ACTION_CANCELLED", "action", action.id,
                      after={"status": "CANCELLED"}, approval_reference=action.id,
                      business_id=business.id)
        session.commit()
        return {"id": action.id, "status": action.status, "audit_event_id": event.id}

    @app.get("/api/audit")
    def audit_history(request: Request, limit: int = Query(default=50, ge=1, le=100),
                      session: Session = Depends(get_session)):
        _user, business, _membership = current_context(request, session)
        rows = list(session.scalars(
            select(AuditEvent).where(AuditEvent.business_id == business.id)
            .order_by(AuditEvent.created_at.desc()).limit(limit)
        ))
        return {"items": [{
            "id": row.id, "actor": row.actor, "action": row.action,
            "target_type": row.target_type, "target_id": row.target_id,
            "before_values": row.before_values, "after_values": row.after_values,
            "approval_reference": row.approval_reference,
            "created_at": row.created_at.isoformat(),
        } for row in rows], "next_cursor": None}

    return app


def _draft_json(draft: Draft) -> dict:
    return {
        "id": draft.id, "intent": draft.intent, "fields": draft.fields,
        "status": draft.status, "version": draft.version,
        "payload_hash": draft.payload_hash,
        "missing_fields": [] if draft.status == "READY" else _missing_for_json(draft),
    }


def _missing_for_json(draft: Draft) -> list[str]:
    # Missing reference records are reported as validation errors rather than hidden defaults.
    return _validate_draft_cache(draft)


def _validate_draft_cache(draft: Draft) -> list[str]:
    fields = draft.fields
    intent = draft.intent
    missing: list[str] = []
    if intent == "SALE":
        if not fields.get("customer_id"): missing.append("customer_id")
        if not fields.get("business_date"): missing.append("business_date")
        if not fields.get("items") and not (fields.get("amount_paise") or fields.get("total_paise")):
            missing.append("amount_paise")
        _append_item_total_missing(fields, missing)
    elif intent == "PURCHASE":
        if not fields.get("supplier_id"): missing.append("supplier_id")
        if not fields.get("business_date"): missing.append("business_date")
        if not fields.get("items") and not (fields.get("amount_paise") or fields.get("total_paise")):
            missing.append("amount_paise")
        _append_item_total_missing(fields, missing)
    elif intent == "EXPENSE":
        for key in ("amount_paise", "description", "business_date"):
            if not fields.get(key): missing.append(key)
    elif intent == "CUSTOMER_RECEIPT":
        for key in ("amount_paise", "business_date", "unallocated_classification"):
            if not fields.get(key): missing.append(key)
        if not fields.get("customer_id") and not fields.get("proposed_customer"):
            missing.append("customer_id")
    else:
        for key in ("amount_paise", "business_date", "unallocated_classification"):
            if not fields.get(key): missing.append(key)
        if not fields.get("supplier_id") and not fields.get("proposed_supplier"):
            missing.append("supplier_id")
    if fields.get("invalid_amount"):
        missing.append("amount_paise")
    return missing


def _append_item_total_missing(fields: dict, missing: list[str]) -> None:
    stated = fields.get("stated_total_paise")
    resolution = fields.get("item_total_resolution")
    if fields.get("items") and stated is not None:
        calculated = sum(item.get("line_total_paise", 0) for item in fields["items"])
        if resolution is None or (resolution == "USE_STATED_TOTAL" and stated != calculated):
            missing.append("resolve_item_total")


def _record_json(session: Session, record: Transaction | Payment | None) -> dict:
    if record is None:
        return {}
    if isinstance(record, Payment):
        allocated = _payment_allocated(session, record.id)
        return {
            "id": record.id, "type": record.type, "customer_id": record.customer_id,
            "supplier_id": record.supplier_id, "amount_paise": record.amount_paise,
            "allocated_paise": allocated,
            "unallocated_paise": record.amount_paise - allocated,
            "unallocated_classification": record.unallocated_classification,
            "business_date": record.business_date.isoformat(),
        }
    reversed_record = session.scalar(
        select(TransactionReversal.id).where(TransactionReversal.transaction_id == record.id)
    ) is not None
    items = list(session.scalars(select(TransactionItem).where(TransactionItem.transaction_id == record.id)))
    allocated = _transaction_allocated(session, record.id)
    return {
        "id": record.id, "type": record.type, "customer_id": record.customer_id,
        "supplier_id": record.supplier_id, "total_paise": record.total_paise,
        "version": record.version,
        "business_date": record.business_date.isoformat(), "description": record.description,
        "allocated_paise": allocated,
        "outstanding_paise": max(0, record.total_paise - allocated),
        "reversed": reversed_record,
        "items": [{
            "id": item.id, "product_id": item.product_id,
            "quantity_milli": item.quantity_milli,
            "unit_price_paise": item.unit_price_paise,
            "line_total_paise": item.line_total_paise,
        } for item in items],
    }


def _active_payment_allocations(session: Session, payment_id: str) -> list[dict]:
    allocation_events = list(session.scalars(select(PaymentAllocation).where(
        PaymentAllocation.payment_id == payment_id,
        PaymentAllocation.event_type == "ALLOCATE",
    )))
    released = set(session.scalars(select(PaymentAllocation.reverses_allocation_event_id).where(
        PaymentAllocation.payment_id == payment_id,
        PaymentAllocation.event_type == "RELEASE",
    )))
    return [{
        "allocation_event_id": event.id,
        "transaction_id": event.transaction_id,
        "amount_paise": event.amount_paise,
        "transaction_version": (session.get(Transaction, event.transaction_id).version
                                if session.get(Transaction, event.transaction_id) else None),
    } for event in allocation_events if event.id not in released]


def _action_json(action: Action) -> dict:
    return {
        "id": action.id, "kind": action.kind, "status": action.status,
        "payload": action.payload, "payload_hash": action.payload_hash,
        "target_versions": action.target_versions,
    }


app = create_app()
