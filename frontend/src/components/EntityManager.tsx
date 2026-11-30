import { useEffect, useState } from "react";
import { api } from "../services/apiClient";
import type { Category, Entity, Product, Store, Unit } from "../types";

type EntityKind = "customers" | "suppliers" | "products" | "services" | "categories" | "units" | "stores";

interface Props {
  onChanged?: () => void | Promise<void>;
}

export default function EntityManager({ onChanged }: Props) {
  const [kind, setKind] = useState<EntityKind>("products");
  const [query, setQuery] = useState("");
  const [customers, setCustomers] = useState<Entity[]>([]);
  const [suppliers, setSuppliers] = useState<Entity[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [units, setUnits] = useState<Unit[]>([]);
  const [stores, setStores] = useState<Store[]>([]);
  const [name, setName] = useState("");
  const [secondary, setSecondary] = useState("");
  const [active, setActive] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function refresh() {
    setError("");
    try {
      const [customerList, supplierList, productList, categoryList, unitList, storeList] =
        await Promise.all([
          api.customers(),
          api.suppliers(),
          api.products(),
          api.categories(),
          api.units(),
          api.stores(),
        ]);
      setCustomers(customerList);
      setSuppliers(supplierList);
      setProducts(productList);
      setCategories(categoryList);
      setUnits(unitList);
      setStores(storeList);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load records.");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function createRecord(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      if (kind === "customers") await api.createCustomer(name);
      if (kind === "suppliers") await api.createSupplier(name);
      if (kind === "products" || kind === "services") {
        await api.createProduct(name, secondary || "unit", undefined, kind === "services" ? "SERVICE" : "PRODUCT");
      }
      if (kind === "categories") await api.createCategory(name);
      if (kind === "units") await api.createUnit(name, secondary);
      if (kind === "stores") await api.createStore(name, secondary || undefined, active);
      setName("");
      setSecondary("");
      setNotice("Record saved.");
      await refresh();
      await onChanged?.();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save the record.");
    }
  }

  const normalizedQuery = query.trim().toLowerCase();
  const visibleEntities: Array<{ id: string; label: string }> =
    kind === "customers"
      ? customers.filter((item) => item.name.toLowerCase().includes(normalizedQuery)).map((item) => ({ id: item.id, label: item.name }))
      : kind === "suppliers"
        ? suppliers.filter((item) => item.name.toLowerCase().includes(normalizedQuery)).map((item) => ({ id: item.id, label: item.name }))
        : kind === "products"
          ? products.filter((item) => item.kind !== "SERVICE" && item.name.toLowerCase().includes(normalizedQuery)).map((item) => ({ id: item.id, label: `${item.name} · ${item.unit_label}` }))
          : kind === "services"
            ? products.filter((item) => item.kind === "SERVICE" && item.name.toLowerCase().includes(normalizedQuery)).map((item) => ({ id: item.id, label: `${item.name} · ${item.unit_label}` }))
            : kind === "categories"
              ? categories.filter((item) => item.name.toLowerCase().includes(normalizedQuery)).map((item) => ({ id: item.id, label: item.name }))
              : kind === "units"
                ? units.filter((item) => item.name.toLowerCase().includes(normalizedQuery)).map((item) => ({ id: item.id, label: `${item.name} · ${item.symbol}` }))
                : stores.filter((item) => item.name.toLowerCase().includes(normalizedQuery)).map((item) => ({ id: item.id, label: `${item.name}${item.active ? "" : " · inactive"}` }));

  return (
    <section className="page-card entity-manager">
      <div className="surface-heading">
        <div>
          <p className="eyebrow">BUSINESS DATA</p>
          <h2>Products, services and parties</h2>
          <p>Search existing records or add a new record manually.</p>
        </div>
      </div>
      <div className="entity-tabs" role="group" aria-label="Entity type">
        {(["products", "services", "customers", "suppliers", "categories", "units", "stores"] as EntityKind[]).map((item) => (
          <button type="button" key={item} className={kind === item ? "active" : ""} aria-pressed={kind === item} onClick={() => setKind(item)}>
            {item}
          </button>
        ))}
      </div>
      <label className="entity-search" htmlFor="entity-search">Search {kind}
        <input id="entity-search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder={`Search ${kind}`} />
      </label>
      <form className="entity-create" onSubmit={createRecord}>
        <label>Name
          <input value={name} onChange={(event) => setName(event.target.value)} required maxLength={120} />
        </label>
        {(kind === "products" || kind === "services") && (
          <label>Unit
            <input value={secondary} onChange={(event) => setSecondary(event.target.value)} required maxLength={32} placeholder="kg, box, hour..." />
          </label>
        )}
        {kind === "units" && (
          <label>Symbol
            <input value={secondary} onChange={(event) => setSecondary(event.target.value)} required maxLength={16} />
          </label>
        )}
        {kind === "stores" && (
          <>
            <label>Address
              <input value={secondary} onChange={(event) => setSecondary(event.target.value)} maxLength={240} />
            </label>
            <label className="entity-active">
              <input type="checkbox" checked={active} onChange={(event) => setActive(event.target.checked)} /> Active
            </label>
          </>
        )}
        <button type="submit" className="button primary">Add {kind.replace(/s$/, "")}</button>
      </form>
      {error && <p className="validation-note" role="alert">{error}</p>}
      {notice && <p className="status-message" role="status">{notice}</p>}
      <ul className="entity-list" aria-label={`${kind} records`}>
        {visibleEntities.map((item) => <li key={item.id}>{item.label}</li>)}
        {visibleEntities.length === 0 && <li className="muted-label">No matching records.</li>}
      </ul>
    </section>
  );
}
