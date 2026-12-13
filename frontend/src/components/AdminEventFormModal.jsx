import { useState } from "react";
import { Plus, Trash2, X } from "lucide-react";

const CATEGORIES = ["concert", "conference", "sports", "theatre"];

function toLocalInputValue(isoString) {
  if (!isoString) return "";
  const d = new Date(isoString);
  const offset = d.getTimezoneOffset();
  const local = new Date(d.getTime() - offset * 60000);
  return local.toISOString().slice(0, 16);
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
      return initialEvent.sections.map((s) => ({
        id: s.id,
        name: s.name,
        ticket_price: String(s.ticket_price),
        seats_available: String(s.seats_available),
      }));
    }
    return [
      { id: null, name: "VIP Lounge", ticket_price: "2999", seats_available: "50" },
      { id: null, name: "General Admission", ticket_price: "999", seats_available: "200" },
    ];
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  function updateSection(idx, field, value) {
    setSections((prev) =>
      prev.map((sec, i) => (i === idx ? { ...sec, [field]: value } : sec))
    );
  }

  function addSectionRow() {
    setSections((prev) => [
      ...prev,
      { id: null, name: "", ticket_price: "", seats_available: "" },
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

    const payload = {
      event_code: eventCode.trim(),
      name: name.trim(),
      venue: venue.trim(),
      category,
      event_datetime: new Date(eventDatetime).toISOString(),
      sections: sections.map((s, idx) => ({
        ...(s.id ? { id: s.id } : {}),
        name: s.name.trim(),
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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-xs">
      <div className="max-h-[92vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h2 className="text-xl font-bold text-slate-900">
            {isEditing ? "Edit Event & Seating Tiers" : "Create New Event (INR)"}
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
                Date & Time
              </label>
              <input
                type="datetime-local"
                required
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
                  Seating Sections & INR (₹) Pricing
                </h3>
                <p className="text-xs text-slate-500">
                  Add multiple tiers (VIP, Gold, Silver) or keep a single tier.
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

            <div className="mt-3 space-y-2.5">
              {sections.map((sec, idx) => (
                <div
                  key={sec.id || `new-${idx}`}
                  className="grid grid-cols-12 items-center gap-2 rounded-xl bg-white p-2.5 shadow-2xs"
                >
                  <div className="col-span-5">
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
                  <div className="col-span-3">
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
                  <div className="col-span-1 text-right">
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
              ))}
            </div>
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
