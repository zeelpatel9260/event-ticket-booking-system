import { useCallback, useEffect, useState } from "react";
import { Mail, Receipt, Ticket, User, X, XCircle } from "lucide-react";
import {
  adminCancelEventBookingRefund,
  fetchEventBookings,
  previewEventBookingRefund,
} from "../api/events";
import { formatDateTimeIST, formatINR } from "../utils/currency";

function toLocalInputValue(isoString) {
  if (!isoString) return "";
  const d = new Date(isoString);
  const offset = d.getTimezoneOffset();
  const local = new Date(d.getTime() - offset * 60000);
  return local.toISOString().slice(0, 16);
}

export default function AdminEventBookingsModal({ event, onClose, onUpdated }) {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");

  const [refundTarget, setRefundTarget] = useState(null);
  const [refundChoice, setRefundChoice] = useState("policy_now"); // full | policy_now | policy_custom
  const [requestedAt, setRequestedAt] = useState(() =>
    toLocalInputValue(new Date().toISOString())
  );
  const [preview, setPreview] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const [processing, setProcessing] = useState(false);

  const loadBookings = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchEventBookings(event.id);
      setBookings(data);
    } catch (err) {
      setError(err?.message || "Failed to load bookings for this event.");
    } finally {
      setLoading(false);
    }
  }, [event.id]);

  useEffect(() => {
    loadBookings();
  }, [loadBookings]);

  const loadPreview = useCallback(
    async (booking, choice, customTime) => {
      if (!booking) return;
      setPreviewLoading(true);
      setPreviewError("");
      try {
        const params =
          choice === "full"
            ? { refund_mode: "full" }
            : choice === "policy_custom" && customTime
              ? {
                  refund_mode: "policy",
                  requested_at: new Date(customTime).toISOString(),
                }
              : { refund_mode: "policy" };

        const data = await previewEventBookingRefund(event.id, booking.id, params);
        setPreview(data);
      } catch (err) {
        setPreview(null);
        setPreviewError(err?.message || "Unable to compute refund preview.");
      } finally {
        setPreviewLoading(false);
      }
    },
    [event.id]
  );

  useEffect(() => {
    if (refundTarget) {
      loadPreview(refundTarget, refundChoice, requestedAt);
    }
  }, [refundTarget, refundChoice, requestedAt, loadPreview]);

  function openRefundPanel(booking) {
    setBanner("");
    setRefundTarget(booking);
    setRefundChoice("policy_now");
    setRequestedAt(toLocalInputValue(new Date().toISOString()));
  }

  async function handleConfirmCancelRefund() {
    if (!refundTarget) return;
    setProcessing(true);
    setPreviewError("");
    try {
      const payload =
        refundChoice === "full"
          ? { refund_mode: "full", reason: "admin_full_refund" }
          : refundChoice === "policy_custom" && requestedAt
            ? {
                refund_mode: "policy",
                requested_at: new Date(requestedAt).toISOString(),
                reason: "admin_policy_refund_at_request_time",
              }
            : {
                refund_mode: "policy",
                reason: "admin_policy_refund",
              };

      const updated = await adminCancelEventBookingRefund(event.id, refundTarget.id, payload);
      setBanner(
        `Booking cancelled for ${refundTarget.user?.name || "attendee"}. Refund processed: ${formatINR(updated.refund_amount)}.`
      );
      setRefundTarget(null);
      setPreview(null);
      await loadBookings();
      onUpdated?.();
    } catch (err) {
      setPreviewError(err?.message || "Failed to process cancellation & refund.");
    } finally {
      setProcessing(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-xs">
      <div className="max-h-[92vh] w-full max-w-4xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-slate-100 pb-4">
          <div>
            <span className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-xs font-semibold text-indigo-700">
              {event.event_code}
            </span>
            <h2 className="mt-1.5 text-xl font-bold text-slate-900">
              Booked Tickets — {event.name}
            </h2>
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

        {banner && (
          <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {banner}
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        {/* Refund Preview & Confirmation Panel */}
        {refundTarget && (
          <div className="mt-4 rounded-2xl border border-amber-200 bg-amber-50/70 p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Cancel &amp; Refund Booking — {refundTarget.user?.name} ({refundTarget.user?.email})
                </h3>
                <p className="text-xs text-slate-600">
                  Booked {refundTarget.tickets} ticket(s) on {formatDateTimeIST(refundTarget.booked_at)} •
                  Total Paid: <strong>{formatINR(refundTarget.total_price)}</strong>
                </p>
              </div>
              <button
                type="button"
                onClick={() => setRefundTarget(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-3">
              <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white p-2.5 text-xs font-medium text-slate-800">
                <input
                  type="radio"
                  name="refundChoice"
                  checked={refundChoice === "full"}
                  onChange={() => setRefundChoice("full")}
                />
                <span>Full Refund (100%)</span>
              </label>
              <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white p-2.5 text-xs font-medium text-slate-800">
                <input
                  type="radio"
                  name="refundChoice"
                  checked={refundChoice === "policy_now"}
                  onChange={() => setRefundChoice("policy_now")}
                />
                <span>Policy Refund (Current Time)</span>
              </label>
              <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white p-2.5 text-xs font-medium text-slate-800">
                <input
                  type="radio"
                  name="refundChoice"
                  checked={refundChoice === "policy_custom"}
                  onChange={() => setRefundChoice("policy_custom")}
                />
                <span>Policy Refund (User Request Time)</span>
              </label>
            </div>

            {refundChoice === "policy_custom" && (
              <div className="mt-3">
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  Time When User Requested Refund
                </label>
                <input
                  type="datetime-local"
                  value={requestedAt}
                  onChange={(e) => setRequestedAt(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>
            )}

            <div className="mt-3 rounded-xl border border-slate-200 bg-white p-3">
              {previewLoading ? (
                <p className="text-xs text-slate-500">Calculating refund amount...</p>
              ) : previewError ? (
                <p className="text-xs font-medium text-rose-600">{previewError}</p>
              ) : preview ? (
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="text-xs text-slate-600">
                    <p>
                      Applied Rule: <strong className="text-slate-900">{preview.applied_rule}</strong>
                    </p>
                    <p>
                      Hours before event:{" "}
                      <strong className="text-slate-900">{preview.hours_before_event}h</strong> (
                      {preview.refund_percentage}% of {formatINR(preview.total_paid)})
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-[11px] font-semibold uppercase text-slate-500">
                      Amount to be Refunded
                    </p>
                    <p className="text-lg font-extrabold text-emerald-700">
                      {formatINR(preview.refund_amount)}
                    </p>
                  </div>
                </div>
              ) : null}
            </div>

            <div className="mt-3 flex justify-end gap-2">
              <button
                type="button"
                disabled={processing}
                onClick={() => setRefundTarget(null)}
                className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Close
              </button>
              <button
                type="button"
                disabled={processing || previewLoading || Boolean(previewError) || !preview}
                onClick={handleConfirmCancelRefund}
                className="rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-rose-700 disabled:opacity-50"
              >
                {processing
                  ? "Processing..."
                  : `Confirm Cancel & Refund ${preview ? formatINR(preview.refund_amount) : ""}`}
              </button>
            </div>
          </div>
        )}

        {/* Bookings List */}
        <div className="mt-5">
          {loading ? (
            <div className="space-y-3">
              {[1, 2].map((n) => (
                <div key={n} className="h-24 animate-pulse rounded-xl bg-slate-200" />
              ))}
            </div>
          ) : bookings.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center">
              <Ticket className="mx-auto h-8 w-8 text-slate-300" />
              <p className="mt-2 text-sm font-semibold text-slate-700">
                No bookings recorded for this event yet.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {bookings.map((b) => (
                <div
                  key={b.id}
                  className="rounded-xl border border-slate-200 bg-slate-50/50 p-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold uppercase ${
                            b.status === "confirmed"
                              ? "bg-emerald-100 text-emerald-800"
                              : "bg-rose-100 text-rose-800"
                          }`}
                        >
                          {b.status}
                        </span>
                        {b.refund_status !== "none" && (
                          <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800">
                            Refunded {formatINR(b.refund_amount)}
                          </span>
                        )}
                        <span className="font-mono text-[11px] text-slate-400">
                          {b.id.slice(0, 8)}
                        </span>
                      </div>

                      <div className="mt-2 flex flex-wrap items-center gap-4 text-sm text-slate-800">
                        <span className="flex items-center gap-1.5 font-semibold">
                          <User className="h-4 w-4 text-indigo-500" />
                          {b.user?.name || "Unknown User"}
                        </span>
                        <span className="flex items-center gap-1.5 text-xs text-slate-600">
                          <Mail className="h-3.5 w-3.5 text-slate-400" />
                          {b.user?.email || "—"}
                        </span>
                      </div>
                    </div>

                    <div className="text-right">
                      <p className="text-sm font-bold text-slate-900">
                        {formatINR(b.total_price)} ({b.tickets} tickets)
                      </p>
                      <p className="text-xs text-slate-500">
                        Booked {formatDateTimeIST(b.booked_at)}
                      </p>
                    </div>
                  </div>

                  {b.items?.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1.5">
                      {b.items.map((item) => (
                        <span
                          key={item.id}
                          className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-700"
                        >
                          <strong>{item.tickets}×</strong> {item.section_name_snapshot} (
                          {formatINR(item.unit_price_snapshot)})
                        </span>
                      ))}
                    </div>
                  )}

                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200/70 pt-2.5">
                    <div className="flex flex-wrap gap-3 text-xs text-slate-500">
                      {b.payment?.razorpay_payment_id && (
                        <span className="flex items-center gap-1 font-mono">
                          <Receipt className="h-3.5 w-3.5 text-indigo-500" />
                          Pay: {b.payment.razorpay_payment_id}
                        </span>
                      )}
                      {b.payment?.razorpay_refund_id && (
                        <span className="font-mono text-amber-700">
                          Refund: {b.payment.razorpay_refund_id}
                        </span>
                      )}
                    </div>

                    {b.status === "confirmed" && (
                      <button
                        type="button"
                        onClick={() => openRefundPanel(b)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Cancel &amp; Refund
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
