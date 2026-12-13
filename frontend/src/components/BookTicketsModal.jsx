import { useMemo, useState } from "react";
import { CreditCard, Minus, Plus, ShieldCheck, X } from "lucide-react";
import { createRazorpayOrder, verifyRazorpayPaymentAndBook } from "../api/payments";
import { useAuth } from "../context/AuthContext";
import { formatDateTimeIST, formatINR } from "../utils/currency";
import { openRazorpayCheckout } from "../utils/razorpay";

export default function BookTicketsModal({ event, onClose, onBooked }) {
  const { user } = useAuth();
  const sections = event?.sections ?? [];
  const [quantities, setQuantities] = useState(() => {
    const initial = {};
    if (sections.length === 1 && sections[0].seats_available > 0) {
      initial[sections[0].id] = 1;
    }
    return initial;
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const selectedItems = useMemo(() => {
    return sections
      .filter((sec) => (quantities[sec.id] || 0) > 0)
      .map((sec) => ({
        section: sec,
        tickets: quantities[sec.id],
        subtotal: Number(sec.ticket_price) * quantities[sec.id],
      }));
  }, [sections, quantities]);

  const totalTickets = selectedItems.reduce((acc, item) => acc + item.tickets, 0);
  const totalAmount = selectedItems.reduce((acc, item) => acc + item.subtotal, 0);

  function adjustQty(section, delta) {
    setError("");
    setQuantities((prev) => {
      const current = prev[section.id] || 0;
      const next = Math.max(0, Math.min(section.seats_available, current + delta));
      return { ...prev, [section.id]: next };
    });
  }

  async function handleCheckout() {
    if (selectedItems.length === 0) {
      setError("Please select at least 1 ticket from a seating section.");
      return;
    }

    setSubmitting(true);
    setError("");

    try {
      const order = await createRazorpayOrder({
        event_id: event.id,
        items: selectedItems.map((item) => ({
          section_id: item.section.id,
          tickets: item.tickets,
        })),
      });

      const paymentProof = await openRazorpayCheckout({ order, user });
      const booking = await verifyRazorpayPaymentAndBook(paymentProof);
      onBooked(booking);
    } catch (err) {
      setError(err?.message || "Payment or booking could not be completed.");
    } finally {
      setSubmitting(false);
    }
  }

  if (!event) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-xs">
      <div className="max-h-[92vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-slate-100 pb-4">
          <div>
            <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
              {event.event_code}
            </span>
            <h2 className="mt-1.5 text-xl font-bold text-slate-900">{event.name}</h2>
            <p className="text-sm text-slate-500">
              {event.venue} • {formatDateTimeIST(event.event_datetime)}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Visual Stage / Arena Header */}
        <div className="mt-4 rounded-xl border border-indigo-100 bg-gradient-to-r from-indigo-600 via-indigo-500 to-violet-600 py-2.5 text-center text-xs font-bold tracking-[0.25em] text-white uppercase shadow-xs">
          Stage / Main Arena
        </div>

        <div className="mt-4 space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Select Seating Sections & Ticket Quantities (INR)
          </p>

          {sections.map((sec) => {
            const qty = quantities[sec.id] || 0;
            const soldOut = sec.seats_available <= 0;

            return (
              <div
                key={sec.id}
                className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3.5 transition ${
                  qty > 0
                    ? "border-indigo-500 bg-indigo-50/40"
                    : "border-slate-200 bg-white"
                }`}
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-slate-900">{sec.name}</span>
                    {soldOut ? (
                      <span className="rounded bg-rose-100 px-2 py-0.5 text-[11px] font-semibold text-rose-700">
                        Sold Out
                      </span>
                    ) : (
                      <span className="rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                        {sec.seats_available} left
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-sm font-bold text-indigo-700">
                    {formatINR(sec.ticket_price)} <span className="font-normal text-slate-500">/ ticket</span>
                  </p>
                </div>

                <div className="flex items-center gap-2.5">
                  <button
                    type="button"
                    disabled={qty <= 0 || submitting}
                    onClick={() => adjustQty(sec, -1)}
                    className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                  >
                    <Minus className="h-4 w-4" />
                  </button>
                  <span className="w-7 text-center text-sm font-bold text-slate-900">{qty}</span>
                  <button
                    type="button"
                    disabled={soldOut || qty >= sec.seats_available || submitting}
                    onClick={() => adjustQty(sec, 1)}
                    className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                  >
                    <Plus className="h-4 w-4" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {/* Order Summary */}
        <div className="mt-5 rounded-xl bg-slate-50 p-4">
          <div className="flex items-center justify-between text-sm text-slate-600">
            <span>Selected Tickets</span>
            <span className="font-semibold text-slate-900">{totalTickets}</span>
          </div>
          {selectedItems.length > 0 && (
            <div className="mt-2 space-y-1 border-t border-slate-200 pt-2 text-xs text-slate-600">
              {selectedItems.map((item) => (
                <div key={item.section.id} className="flex justify-between">
                  <span>
                    {item.tickets} × {item.section.name} ({formatINR(item.section.ticket_price)})
                  </span>
                  <span className="font-medium text-slate-800">{formatINR(item.subtotal)}</span>
                </div>
              ))}
            </div>
          )}
          <div className="mt-3 flex items-center justify-between border-t border-slate-200 pt-3">
            <span className="text-base font-bold text-slate-900">Total Payable</span>
            <span className="text-xl font-extrabold text-indigo-700">
              {formatINR(totalAmount)}
            </span>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
            {error}
          </div>
        )}

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
          <p className="flex items-center gap-1.5 text-xs text-slate-500">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            Secured by Razorpay Test-Mode Gateway (INR)
          </p>
          <div className="flex gap-2.5">
            <button
              type="button"
              disabled={submitting}
              onClick={onClose}
              className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={totalTickets < 1 || submitting}
              onClick={handleCheckout}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              <CreditCard className="h-4 w-4" />
              {submitting ? "Opening Razorpay..." : `Pay ${formatINR(totalAmount)}`}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
