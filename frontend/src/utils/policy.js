export const POLICY_PRESETS = {
  tiered: {
    label: "Standard Tiered (90% ≥48h, 50% ≥24h)",
    policy: {
      no_refund: false,
      rules: [
        { hours_before: 48, refund_percentage: 90 },
        { hours_before: 24, refund_percentage: 50 },
      ],
    },
  },
  full: {
    label: "Full Refund Anytime Before Event (100%)",
    policy: {
      no_refund: false,
      rules: [{ hours_before: 0, refund_percentage: 100 }],
    },
  },
  no_refund: {
    label: "No Refund Once Booked (0%)",
    policy: {
      no_refund: true,
      rules: [],
    },
  },
};

export function formatPolicyLines(policy) {
  if (!policy) {
    return ["100% refund if cancelled before the event starts."];
  }
  if (policy.no_refund) {
    return ["No refund once booked (0% refundable)."];
  }
  const rules = [...(policy.rules || [])].sort(
    (a, b) => Number(b.hours_before) - Number(a.hours_before)
  );
  if (rules.length === 0) {
    return ["No refund once booked (0% refundable)."];
  }
  const lines = rules.map((r) =>
    Number(r.hours_before) > 0
      ? `${r.refund_percentage}% refund if cancelled at least ${r.hours_before} hours before the event.`
      : `${r.refund_percentage}% refund if cancelled any time before the event starts.`
  );
  const lowestHours = Math.min(...rules.map((r) => Number(r.hours_before)));
  if (lowestHours > 0) {
    lines.push(`0% refund within ${lowestHours} hours of event start.`);
  }
  return lines;
}

export function getPolicyBadgeText(policy) {
  if (!policy) return "100% Refundable";
  if (policy.no_refund || !policy.rules?.length) return "No Refund";
  const maxPct = Math.max(...policy.rules.map((r) => Number(r.refund_percentage || 0)));
  if (maxPct <= 0) return "No Refund";
  if (maxPct === 100 && policy.rules.length === 1 && Number(policy.rules[0].hours_before) === 0) {
    return "100% Refundable";
  }
  return `Up to ${maxPct}% Refund`;
}
