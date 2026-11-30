const MAX_SAFE_INTEGER = BigInt(Number.MAX_SAFE_INTEGER);

export function parseScaledInteger(value: string, decimalPlaces: number): number | null {
  const match = /^(\d+)(?:\.(\d+))?$/.exec(value.trim());
  if (!match || !Number.isInteger(decimalPlaces) || decimalPlaces < 0) return null;

  const fraction = match[2] ?? "";
  if (fraction.length > decimalPlaces) return null;

  const scale = 10n ** BigInt(decimalPlaces);
  const scaled = BigInt(match[1]) * scale
    + BigInt(fraction.padEnd(decimalPlaces, "0") || "0");
  if (scaled <= 0n || scaled > MAX_SAFE_INTEGER) return null;
  return Number(scaled);
}

export function formatScaledInteger(value: number, decimalPlaces: number): string {
  if (!Number.isSafeInteger(value) || value < 0 || !Number.isInteger(decimalPlaces) || decimalPlaces < 0) {
    throw new RangeError("A non-negative safe integer and valid scale are required.");
  }
  const scale = 10n ** BigInt(decimalPlaces);
  const scaled = BigInt(value);
  const whole = (scaled / scale).toString();
  if (decimalPlaces === 0) return whole;
  const fraction = (scaled % scale).toString().padStart(decimalPlaces, "0");
  return `${whole}.${fraction}`;
}

export function formatRupees(paise: number): string {
  if (!Number.isSafeInteger(paise) || paise < 0) {
    throw new RangeError("Paise must be a non-negative safe integer.");
  }
  const [whole, fraction] = formatScaledInteger(paise, 2).split(".");
  const groupedWhole = new Intl.NumberFormat("en-IN", {
    maximumFractionDigits: 0,
  }).format(BigInt(whole));
  return `₹${groupedWhole}.${fraction}`;
}

export function calculateLineTotalPaise(quantityMilli: number, unitPricePaise: number): number | null {
  if (!Number.isSafeInteger(quantityMilli) || quantityMilli <= 0
      || !Number.isSafeInteger(unitPricePaise) || unitPricePaise <= 0) {
    return null;
  }
  const total = (BigInt(quantityMilli) * BigInt(unitPricePaise) + 500n) / 1000n;
  if (total <= 0n || total > MAX_SAFE_INTEGER) return null;
  return Number(total);
}
