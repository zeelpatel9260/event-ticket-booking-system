import { useEffect, useState } from "react";
import { Calendar, MapPin, Receipt, RefreshCw, Ticket, XCircle } from "lucide-react";
import { cancelBooking, fetchMyBookings, previewMyBookingRefund } from "../api/bookings";
import ConfirmDialog from "../components/ConfirmDialog";
import { formatDateTimeIST, formatINR } from "../utils/currency";

export default function MyBookingsPage() {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [cancelTarget, setCancelTarget] = useState(null);
  const [refundPreview, setRefundPreview] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  async function loadBookings() {
    setLoading(true);
    setError("");
    try {
      const data = await fetchMyBookings();
      setBookings(data);
    } catch (err) {
      setError(err?.message || "Failed to load your bookings.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadBookings();
  }, []);

  async function openCancelDialog(booking) {
    setCancelTarget(booking);
    setRefundPreview(null);
    setPreviewLoading(true);
    try {
      const preview = await previewMyBookingRefund(booking.id);
      setRefundPreview(preview);
    } catch (err) {
      setError(err?.message || "Could not preview refund amount.");
      setCancelTarget(null);
    } finally {
      setPreviewLoading(false);
    }
  }

  async function confirmCancel() {
    if (!cancelTarget) return;
    setCancelling(true);
    setError("");
    try {
      await cancelBooking(cancelTarget.id);
      setCancelTarget(null);
      setRefundPreview(null);
      await loadBookings();
    } catch (err) {
      setError(err?.message || "Could not cancel booking.");
      setCancelTarget(null);
    } finally {
      setCancelling(false);
    }
  }

  const cancelMessage = (() => {
    if (!cancelTarget) return "";
    if (previewLoading) {
      return `Calculating refund amount for "${cancelTarget.event?.name}"...`;
    }
    if (refundPreview) {
      return `Cancelling ${cancelTarget.tickets} ticket(s) for "${cancelTarget.event?.name}". Total Paid: ${formatINR(refundPreview.total_paid)} • Applied Policy: ${refundPreview.applied_rule} • Amount to be Refunded: ${formatINR(refundPreview.refund_amount)}.`;
    }
    return `Are you sure you want to cancel ${cancelTarget.tickets} ticket(s) for "${cancelTarget.event?.name}"?`;
  })();

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Bookings &amp; Refunds</h1>
          <p className="mt-1 text-sm text-slate-500">
            Track your confirmed tickets, payment receipts, and cancellation refunds.
          </p>
        </div>
        <button
          type="button"
          onClick={loadBookings}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-4 w-4" />
          Refresh
        </button>
      </div>

      {error && (
        <div className="mb-5 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-4">
          {[1, 2].map((n) => (
            <div key={n} className="h-40 animate-pulse rounded-2xl bg-slate-200" />
          ))}
        </div>
      ) : bookings.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <Ticket className="mx-auto h-10 w-10 text-slate-300" />
          <p className="mt-3 text-base font-semibold text-slate-700">No bookings yet</p>
          <p className="mt-1 text-sm text-slate-500">
            Head to Explore Events to reserve your seats!
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {bookings.map((b) => {
            const eventStarted = b.event
              ? new Date(b.event.event_datetime) <= new Date()
              : false;
            const canCancel = b.status === "confirmed" && !eventStarted;

            return (
              <div
                key={b.id}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                          b.status === "confirmed"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-rose-100 text-rose-800"
                        }`}
                      >
                        {b.status}
                      </span>
                      {b.status === "cancelled" && (
                        <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                          Refund {b.refund_status === "none" ? "₹0.00 (No Refund)" : `${b.refund_status}: ${formatINR(b.refund_amount)}`}
                        </span>
                      )}
                      <span className="font-mono text-xs text-slate-400">
                        {b.event?.event_code}
                      </span>
                    </div>

                    <h3 className="mt-2 text-lg font-bold text-slate-900">
                      {b.event?.name || "Event"}
                    </h3>
                    {b.event && (
                      <div className="mt-1 flex flex-wrap gap-4 text-sm text-slate-600">
                        <span className="flex items-center gap-1.5">
                          <MapPin className="h-4 w-4 text-indigo-500" />
                          {b.event.venue}
                        </span>
                        <span className="flex items-center gap-1.5">
                          <Calendar className="h-4 w-4 text-indigo-500" />
                          {formatDateTimeIST(b.event.event_datetime)}
                        </span>
                      </div>
                    )}
                  </div>

                  <div className="text-right">
                    <p className="text-xs text-slate-500">Total Paid ({b.tickets} tickets)</p>
                    <p className="text-xl font-extrabold text-slate-900">
                      {formatINR(b.total_price)}
                    </p>
                    <p className="mt-0.5 text-xs text-slate-400">
                      Booked {formatDateTimeIST(b.booked_at)}
                    </p>
                  </div>
                </div>

                {/* Section Breakdown */}
                {b.items?.length > 0 && (
                  <div className="mt-4 flex flex-wrap gap-2 rounded-xl bg-slate-50 p-3">
                    {b.items.map((item) => (
                      <div
                        key={item.id}
                        className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700"
                      >
                        <strong>{item.tickets}×</strong> {item.section_name_snapshot} @{" "}
                        {formatINR(item.unit_price_snapshot)} ={" "}
                        <strong className="text-slate-900">
                          {formatINR(item.subtotal_price)}
                        </strong>
                      </div>
                    ))}
                  </div>
                )}

                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
                  <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500">
                    {b.payment?.razorpay_payment_id && (
                      <span className="flex items-center gap-1 font-mono">
                        <Receipt className="h-3.5 w-3.5 text-indigo-500" />
                        Pay ID: {b.payment.razorpay_payment_id}
                      </span>
                    )}
                    {b.payment?.razorpay_refund_id && (
                      <span className="font-mono text-amber-700">
                        Refund ID: {b.payment.razorpay_refund_id}
                      </span>
                    )}
                  </div>

                  {canCancel && (
                    <button
                      type="button"
                      onClick={() => openCancelDialog(b)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-100"
                    >
                      <XCircle className="h-4 w-4" />
                      Cancel Booking &amp; Refund
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Confirm Booking Cancellation"
        message={cancelMessage}
        confirmLabel={
          refundPreview
            ? `Confirm Cancel (${formatINR(refundPreview.refund_amount)} Refund)`
            : "Yes, Cancel Booking"
        }
        loading={cancelling || previewLoading}
        onConfirm={confirmCancel}
        onCancel={() => {
          setCancelTarget(null);
          setRefundPreview(null);
        }}
      />
    </div>
  );
}
