const inrFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function formatINR(value) {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) {
    return "₹0.00";
  }
  return inrFormatter.format(num);
}

export function formatEventPriceRange(event) {
  const sections = event?.sections ?? [];
  if (sections.length === 0) {
    return formatINR(event?.ticket_price ?? 0);
  }
  const prices = sections.map((s) => Number(s.ticket_price));
  const min = Math.min(...prices);
  const max = Math.max(...prices);
  if (min === max) {
    return formatINR(min);
  }
  return `${formatINR(min)} – ${formatINR(max)}`;
}

export function formatDateTimeIST(isoString) {
  if (!isoString) return "";
  return new Date(isoString).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}
