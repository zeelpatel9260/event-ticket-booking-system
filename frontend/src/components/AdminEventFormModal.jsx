import { useState } from "react";
import { ArrowDown, ArrowUp, Plus, ShieldAlert, Trash2, X } from "lucide-react";
import { POLICY_PRESETS } from "../utils/policy";

const CATEGORIES = ["concert", "conference", "sports", "theatre"];

function toLocalInputValue(isoString) {
  if (!isoString) return "";
  const d = new Date(isoString);
  const offset = d.getTimezoneOffset();
  const local = new Date(d.getTime() - offset * 60000);
  return local.toISOString().slice(0, 16);
}

function detectPolicyPreset(policy) {
  if (!policy) return "tiered";
  if (policy.no_refund) return "no_refund";
  const rules = policy.rules || [];
  if (
    rules.length === 1 &&
    Number(rules[0].hours_before) === 0 &&
    Number(rules[0].refund_percentage) === 100
  ) {
    return "full";
  }
  if (
    rules.length === 2 &&
    Number(rules[0].hours_before) === 48 &&
    Number(rules[0].refund_percentage) === 90 &&
    Number(rules[1].hours_before) === 24 &&
    Number(rules[1].refund_percentage) === 50
  ) {
    return "tiered";
  }
  return "custom";
}

export default function AdminEventFormModal({ initialEvent, onClose, onSave }) {
  const isEditing = Boolean(initialEvent);
  const [eventCode, setEventCode] = useState(initialEvent?.event_code || "");
  const [name, setName] = useState(initialEvent?.name || "");
  const [venue, setVenue] = useState(initialEvent?.venue || "");
  const [category, setCategory] = useState(initialEvent?.category || "concert");
  const [eventDatetime, setEventDatetime] = useState(
    initialEvent ? toLocalInputValue(initialEvent.event_datetime) : ""
  );
  const [sections, setSections] = useState(() => {
    if (initialEvent?.sections?.length) {
      return [...initialEvent.sections]
        .sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0))
        .map((s) => ({
          id: s.id,
          name: s.name,
          description: s.description || "",
          ticket_price: String(s.ticket_price),
          seats_available: String(s.seats_available),
        }));
    }
    return [
      {
        id: null,
        name: "VIP Lounge",
        description: "Front-row access with lounge entry",
        ticket_price: "2999",
        seats_available: "50",
      },
      {
        id: null,
        name: "General Admission",
        description: "Standard arena entry",
        ticket_price: "999",
        seats_available: "200",
      },
    ];
  });

  const [policyPreset, setPolicyPreset] = useState(() =>
    initialEvent?.cancellation_policy
      ? detectPolicyPreset(initialEvent.cancellation_policy)
      : "tiered"
  );
  const [noRefund, setNoRefund] = useState(() =>
    Boolean(initialEvent?.cancellation_policy?.no_refund)
  );
  const [policyRules, setPolicyRules] = useState(() => {
    if (initialEvent?.cancellation_policy?.rules?.length) {
      return initialEvent.cancellation_policy.rules.map((r) => ({
        hours_before: String(r.hours_before),
        refund_percentage: String(r.refund_percentage),
      }));
    }
    return POLICY_PRESETS.tiered.policy.rules.map((r) => ({
      hours_before: String(r.hours_before),
      refund_percentage: String(r.refund_percentage),
    }));
  });

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  function handlePresetChange(presetKey) {
    setPolicyPreset(presetKey);
    if (presetKey === "custom") {
      setNoRefund(false);
      if (policyRules.length === 0) {
        setPolicyRules([{ hours_before: "24", refund_percentage: "50" }]);
      }
      return;
    }
    const preset = POLICY_PRESETS[presetKey].policy;
    setNoRefund(preset.no_refund);
    setPolicyRules(
      preset.rules.map((r) => ({
        hours_before: String(r.hours_before),
        refund_percentage: String(r.refund_percentage),
      }))
    );
  }

  function addPolicyRule() {
    setPolicyPreset("custom");
    setNoRefund(false);
    setPolicyRules((prev) => [...prev, { hours_before: "12", refund_percentage: "25" }]);
  }

  function updatePolicyRule(idx, field, value) {
    setPolicyPreset("custom");
    setPolicyRules((prev) =>
      prev.map((rule, i) => (i === idx ? { ...rule, [field]: value } : rule))
    );
  }

  function removePolicyRule(idx) {
    setPolicyPreset("custom");
    setPolicyRules((prev) => prev.filter((_, i) => i !== idx));
  }

  function updateSection(idx, field, value) {
    setSections((prev) =>
      prev.map((sec, i) => (i === idx ? { ...sec, [field]: value } : sec))
    );
  }

  function moveSection(idx, direction) {
    const targetIdx = idx + direction;
    if (targetIdx < 0 || targetIdx >= sections.length) return;
    setSections((prev) => {
      const next = [...prev];
      const [moved] = next.splice(idx, 1);
      next.splice(targetIdx, 0, moved);
      return next;
    });
  }

  function addSectionRow() {
    setSections((prev) => [
      ...prev,
      { id: null, name: "", description: "", ticket_price: "", seats_available: "" },
    ]);
  }

  function removeSectionRow(idx) {
    if (sections.length <= 1) return;
    setSections((prev) => prev.filter((_, i) => i !== idx));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    if (!eventDatetime) {
      setError("Please select an event date and time.");
      return;
    }

    const parsedDate = new Date(eventDatetime);
    if (Number.isNaN(parsedDate.getTime()) || parsedDate <= new Date()) {
      setError("Event date and time must be in the future.");
      return;
    }

    const cancellationPolicy = noRefund
      ? { no_refund: true, rules: [] }
      : {
          no_refund: false,
          rules: policyRules.map((r) => ({
            hours_before: Number.parseInt(r.hours_before, 10),
            refund_percentage: Number.parseInt(r.refund_percentage, 10),
          })),
        };

    const payload = {
      event_code: eventCode.trim(),
      name: name.trim(),
      venue: venue.trim(),
      category,
      event_datetime: parsedDate.toISOString(),
      cancellation_policy: cancellationPolicy,
      sections: sections.map((s, idx) => ({
        ...(s.id ? { id: s.id } : {}),
        name: s.name.trim(),
        description: s.description.trim() || null,
        ticket_price: Number(s.ticket_price),
        seats_available: Number.parseInt(s.seats_available, 10),
        sort_order: idx,
      })),
    };

    setSaving(true);
    try {
      await onSave(payload);
    } catch (err) {
      setError(err?.message || "Failed to save event.");
    } finally {
      setSaving(false);
    }
  }

  const minDateTime = toLocalInputValue(new Date().toISOString());

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-xs">
      <div className="max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h2 className="text-xl font-bold text-slate-900">
            {isEditing ? "Edit Event & Seating Tiers" : "Create New Event"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">
                Event Code
              </label>
              <input
                type="text"
                required
                value={eventCode}
                onChange={(e) => setEventCode(e.target.value)}
                placeholder="MUM-CONC-2026"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">
                Category
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm capitalize focus:border-indigo-500 focus:outline-none"
              >
                {CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">
              Event Name
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Arijit Singh India Tour"
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">
                Venue
              </label>
              <input
                type="text"
                required
                value={venue}
                onChange={(e) => setVenue(e.target.value)}
                placeholder="DY Patil Stadium, Navi Mumbai"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">
                Date &amp; Time (Future Only)
              </label>
              <input
                type="datetime-local"
                required
                min={minDateTime}
                value={eventDatetime}
                onChange={(e) => setEventDatetime(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          {/* Multi-section seating arrangement */}
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-800">
                  Seating Sections &amp; Pricing
                </h3>
                <p className="text-xs text-slate-500">
                  Arrange display order, add descriptions to highlight perks, and set seat counts.
                </p>
              </div>
              <button
                type="button"
                onClick={addSectionRow}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Section
              </button>
            </div>

            <div className="mt-3 space-y-3">
              {sections.map((sec, idx) => (
                <div
                  key={sec.id || `new-${idx}`}
                  className="space-y-2 rounded-xl border border-slate-200/80 bg-white p-3 shadow-2xs"
                >
                  <div className="grid grid-cols-12 items-center gap-2">
                    <div className="col-span-4">
                      <input
                        type="text"
                        required
                        value={sec.name}
                        onChange={(e) => updateSection(idx, "name", e.target.value)}
                        placeholder="Section name"
                        className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                      />
                    </div>
                    <div className="col-span-3">
                      <input
                        type="number"
                        min="0"
                        step="0.01"
                        required
                        value={sec.ticket_price}
                        onChange={(e) => updateSection(idx, "ticket_price", e.target.value)}
                        placeholder="Price ₹"
                        className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                      />
                    </div>
                    <div className="col-span-2">
                      <input
                        type="number"
                        min="0"
                        step="1"
                        required
                        value={sec.seats_available}
                        onChange={(e) => updateSection(idx, "seats_available", e.target.value)}
                        placeholder="Seats"
                        className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                      />
                    </div>
                    <div className="col-span-3 flex items-center justify-end gap-1">
                      <button
                        type="button"
                        disabled={idx === 0}
                        onClick={() => moveSection(idx, -1)}
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800 disabled:opacity-30"
                        title="Move section up"
                      >
                        <ArrowUp className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        disabled={idx === sections.length - 1}
                        onClick={() => moveSection(idx, 1)}
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800 disabled:opacity-30"
                        title="Move section down"
                      >
                        <ArrowDown className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        disabled={sections.length <= 1}
                        onClick={() => removeSectionRow(idx)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-30"
                        title="Remove section"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                  <input
                    type="text"
                    maxLength={500}
                    value={sec.description}
                    onChange={(e) => updateSection(idx, "description", e.target.value)}
                    placeholder="Section description (e.g., Front-row stage view, complimentary refreshments)"
                    className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-700 focus:border-indigo-500 focus:outline-none"
                  />
                </div>
              ))}
            </div>
          </div>

          {/* Per-Event Cancellation & Refund Policy */}
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-indigo-600" />
                <div>
                  <h3 className="text-sm font-bold text-slate-800">
                    Cancellation &amp; Refund Policy
                  </h3>
                  <p className="text-xs text-slate-500">
                    Choose a standard template or customize refund percentages and cut-off hours.
                  </p>
                </div>
              </div>
              {!noRefund && (
                <button
                  type="button"
                  onClick={addPolicyRule}
                  className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Tier
                </button>
              )}
            </div>

            <div className="mt-3">
              <select
                value={policyPreset}
                onChange={(e) => handlePresetChange(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-800 focus:border-indigo-500 focus:outline-none"
              >
                <option value="tiered">{POLICY_PRESETS.tiered.label}</option>
                <option value="full">{POLICY_PRESETS.full.label}</option>
                <option value="no_refund">{POLICY_PRESETS.no_refund.label}</option>
                <option value="custom">Custom Refund Tiers</option>
              </select>
            </div>

            {noRefund ? (
              <p className="mt-2.5 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                Strict no-refund policy: Attendees receive ₹0.00 refund once tickets are booked.
              </p>
            ) : (
              <div className="mt-3 space-y-2">
                {policyRules.map((rule, idx) => (
                  <div
                    key={`rule-${idx}`}
                    className="grid grid-cols-12 items-center gap-2 rounded-xl bg-white p-2.5 shadow-2xs"
                  >
                    <div className="col-span-5">
                      <label className="mb-0.5 block text-[11px] font-medium text-slate-500">
                        Hours Before Event (0 = anytime)
                      </label>
                      <input
                        type="number"
                        min="0"
                        max="8760"
                        required
                        value={rule.hours_before}
                        onChange={(e) =>
                          updatePolicyRule(idx, "hours_before", e.target.value)
                        }
                        className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                      />
                    </div>
                    <div className="col-span-5">
                      <label className="mb-0.5 block text-[11px] font-medium text-slate-500">
                        Refund Percentage (%)
                      </label>
                      <input
                        type="number"
                        min="0"
                        max="100"
                        required
                        value={rule.refund_percentage}
                        onChange={(e) =>
                          updatePolicyRule(idx, "refund_percentage", e.target.value)
                        }
                        className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                      />
                    </div>
                    <div className="col-span-2 pt-4 text-right">
                      <button
                        type="button"
                        disabled={policyRules.length <= 1}
                        onClick={() => removePolicyRule(idx)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-30"
                        title="Remove tier"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          )}

          <div className="flex justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-xl bg-indigo-600 px-5 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              {saving ? "Saving..." : isEditing ? "Update Event" : "Create Event"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
