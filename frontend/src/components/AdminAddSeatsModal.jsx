import { useState } from "react";
import { PlusCircle, X } from "lucide-react";
import { formatINR } from "../utils/currency";

export default function AdminAddSeatsModal({ event, onClose, onAdd }) {
  const sections = event?.sections ?? [];
  const [sectionId, setSectionId] = useState(sections[0]?.id || "");
  const [seats, setSeats] = useState("25");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    const count = Number.parseInt(seats, 10);
    if (!Number.isInteger(count) || count < 1) {
      setError("Enter a whole number of at least 1 seat.");
      return;
    }

    setSaving(true);
    setError("");
    try {
      const payload =
        sections.length > 1 ? { seats: count, section_id: sectionId } : { seats: count };
      await onAdd(event.id, payload);
    } catch (err) {
      setError(err?.message || "Failed to add seats.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-xs">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <h3 className="text-lg font-bold text-slate-900">Add Seats — {event.name}</h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          {sections.length > 1 && (
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">
                Target Seating Section
              </label>
              <select
                value={sectionId}
                onChange={(e) => setSectionId(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              >
                {sections.map((sec) => (
                  <option key={sec.id} value={sec.id}>
                    {sec.name} ({formatINR(sec.ticket_price)} • {sec.seats_available} left)
                  </option>
                ))}
              </select>
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">
              Seats to Add
            </label>
            <input
              type="number"
              min="1"
              step="1"
              required
              value={seats}
              onChange={(e) => setSeats(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
              {error}
            </div>
          )}

          <div className="flex justify-end gap-2.5">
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
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <PlusCircle className="h-4 w-4" />
              {saving ? "Adding..." : "Add Seats"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
