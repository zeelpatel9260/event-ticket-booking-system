import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Ban,
  Edit3,
  PauseCircle,
  PlayCircle,
  Plus,
  PlusCircle,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Users,
} from "lucide-react";
import {
  addEventSeats,
  cancelAllEventBookings,
  createEvent,
  deleteEvent,
  fetchUpcomingEvents,
  pauseEventBooking,
  resumeEventBooking,
  searchEvents,
  updateEvent,
} from "../api/events";
import AdminAddSeatsModal from "../components/AdminAddSeatsModal";
import AdminEventBookingsModal from "../components/AdminEventBookingsModal";
import AdminEventFormModal from "../components/AdminEventFormModal";
import ConfirmDialog from "../components/ConfirmDialog";
import { formatDateTimeIST, formatEventPriceRange, formatINR } from "../utils/currency";
import { getPolicyBadgeText } from "../utils/policy";

export default function AdminEventsPage() {
  const [events, setEvents] = useState([]);
  const [statusFilter, setStatusFilter] = useState("all"); // all | active | paused | deleted
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");

  const [formModalOpen, setFormModalOpen] = useState(false);
  const [editingEvent, setEditingEvent] = useState(null);
  const [addSeatsTarget, setAddSeatsTarget] = useState(null);
  const [bookingsTarget, setBookingsTarget] = useState(null);
  const [pauseTarget, setPauseTarget] = useState(null);
  const [bulkCancelTarget, setBulkCancelTarget] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [actionLoading, setActionLoading] = useState(false);

  const loadEvents = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await searchEvents({ include_past: true, include_deleted: true });
      setEvents(data);
    } catch {
      try {
        setEvents(await fetchUpcomingEvents());
      } catch (err) {
        setError(err?.message || "Failed to load events.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadEvents();
  }, [loadEvents]);

  useEffect(() => {
    function handleFocus() {
      loadEvents();
    }
    window.addEventListener("focus", handleFocus);
    return () => window.removeEventListener("focus", handleFocus);
  }, [loadEvents]);

  const counts = useMemo(() => {
    const active = events.filter((e) => !e.deleted_at).length;
    const paused = events.filter((e) => !e.deleted_at && e.is_booking_paused).length;
    const deleted = events.filter((e) => Boolean(e.deleted_at)).length;
    return { all: events.length, active, paused, deleted };
  }, [events]);

  const visibleEvents = useMemo(() => {
    if (statusFilter === "active") return events.filter((e) => !e.deleted_at);
    if (statusFilter === "paused")
      return events.filter((e) => !e.deleted_at && e.is_booking_paused);
    if (statusFilter === "deleted") return events.filter((e) => Boolean(e.deleted_at));
    return events;
  }, [events, statusFilter]);

  async function handleSaveEvent(payload) {
    if (editingEvent) {
      await updateEvent(editingEvent.id, payload);
      setBanner(`Updated event "${payload.name}".`);
    } else {
      await createEvent(payload);
      setBanner(`Created event "${payload.name}".`);
    }
    setFormModalOpen(false);
    setEditingEvent(null);
    await loadEvents();
  }

  async function handleAddSeats(eventId, payload) {
    await addEventSeats(eventId, payload);
    setAddSeatsTarget(null);
    setBanner(`Added ${payload.seats} seat(s) successfully.`);
    await loadEvents();
  }

  async function confirmToggleBookingPause() {
    if (!pauseTarget) return;
    setActionLoading(true);
    setError("");
    try {
      if (pauseTarget.is_booking_paused) {
        await resumeEventBooking(pauseTarget.id);
        setBanner(`Resumed bookings for "${pauseTarget.name}".`);
      } else {
        await pauseEventBooking(pauseTarget.id);
        setBanner(`Paused bookings for "${pauseTarget.name}".`);
      }
      setPauseTarget(null);
      await loadEvents();
    } catch (err) {
      setError(err?.message || "Failed to update booking status.");
      setPauseTarget(null);
    } finally {
      setActionLoading(false);
    }
  }

  async function confirmBulkCancel() {
    if (!bulkCancelTarget) return;
    setActionLoading(true);
    setError("");
    try {
      const summary = await cancelAllEventBookings(bulkCancelTarget.id);
      setBanner(
        `Cancelled ${summary.cancelled_count} booking(s), restored ${summary.tickets_restored} seat(s), and initiated ${summary.refunds_initiated_count} refund(s) totaling ${formatINR(summary.total_refund_amount)}.`
      );
      setBulkCancelTarget(null);
      await loadEvents();
    } catch (err) {
      setError(err?.message || "Failed to cancel bookings.");
      setBulkCancelTarget(null);
    } finally {
      setActionLoading(false);
    }
  }

  async function confirmDeleteEvent() {
    if (!deleteTarget) return;
    setActionLoading(true);
    setError("");
    try {
      await deleteEvent(deleteTarget.id);
      setBanner(`Soft-deleted event "${deleteTarget.name}".`);
      setDeleteTarget(null);
      await loadEvents();
    } catch (err) {
      setError(err?.message || "Cannot delete event.");
      setDeleteTarget(null);
    } finally {
      setActionLoading(false);
    }
  }

  const filterTabs = [
    { key: "all", label: `All (${counts.all})` },
    { key: "active", label: `Active (${counts.active})` },
    { key: "paused", label: `Paused (${counts.paused})` },
    { key: "deleted", label: `Soft Deleted (${counts.deleted})` },
  ];

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Admin Event Studio</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage multi-section events, pause/resume bookings, inspect soft-deleted events, and
            handle refunds.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={loadEvents}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => {
              setEditingEvent(null);
              setFormModalOpen(true);
            }}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            Create Event
          </button>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="mb-5 flex flex-wrap gap-2">
        {filterTabs.map((tab) => (
          <button
            key={tab.key}
            type="button"
            onClick={() => setStatusFilter(tab.key)}
            className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
              statusFilter === tab.key
                ? "bg-indigo-600 text-white shadow-xs"
                : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {banner && (
        <div className="mb-5 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {banner}
        </div>
      )}

      {error && (
        <div className="mb-5 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-28 animate-pulse rounded-2xl bg-slate-200" />
          ))}
        </div>
      ) : visibleEvents.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <p className="font-semibold text-slate-700">No events in this view</p>
          <p className="mt-1 text-sm text-slate-500">
            Switch filter tabs or click &quot;Create Event&quot; to publish one.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {visibleEvents.map((ev) => {
            const isDeleted = Boolean(ev.deleted_at);
            const isPaused = Boolean(ev.is_booking_paused);

            return (
              <div
                key={ev.id}
                className={`rounded-2xl border p-5 shadow-xs ${
                  isDeleted
                    ? "border-rose-200 bg-rose-50/40 opacity-85"
                    : "border-slate-200 bg-white"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-xs font-semibold text-indigo-700">
                        {ev.event_code}
                      </span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium capitalize text-slate-700">
                        {ev.category}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-800">
                        <ShieldCheck className="h-3.5 w-3.5" />
                        {getPolicyBadgeText(ev.cancellation_policy)}
                      </span>
                      {isPaused && !isDeleted && (
                        <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800">
                          Bookings Paused
                        </span>
                      )}
                      {isDeleted && (
                        <span className="rounded bg-rose-100 px-2 py-0.5 text-xs font-semibold text-rose-700">
                          Soft Deleted • {formatDateTimeIST(ev.deleted_at)}
                        </span>
                      )}
                    </div>
                    <h3 className="mt-1.5 text-lg font-bold text-slate-900">{ev.name}</h3>
                    <p className="text-sm text-slate-500">
                      {ev.venue} • {formatDateTimeIST(ev.event_datetime)}
                    </p>
                  </div>

                  <div className="text-right">
                    <p className="text-sm font-bold text-slate-900">
                      {formatEventPriceRange(ev)}
                    </p>
                    <p className="text-xs font-medium text-emerald-700">
                      {ev.seats_available} total seats left
                    </p>
                  </div>
                </div>

                {ev.sections?.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {ev.sections.map((sec) => (
                      <span
                        key={sec.id}
                        title={sec.description || undefined}
                        className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-700"
                      >
                        <strong>{sec.name}</strong>: {formatINR(sec.ticket_price)} •{" "}
                        {sec.seats_available} left
                        {sec.description ? ` — ${sec.description}` : ""}
                      </span>
                    ))}
                  </div>
                )}

                <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
                  <button
                    type="button"
                    onClick={() => setBookingsTarget(ev)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
                  >
                    <Users className="h-3.5 w-3.5" />
                    View Bookings
                  </button>

                  {!isDeleted && (
                    <>
                      <button
                        type="button"
                        onClick={() => {
                          setEditingEvent(ev);
                          setFormModalOpen(true);
                        }}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        Edit
                      </button>

                      <button
                        type="button"
                        onClick={() => setAddSeatsTarget(ev)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                      >
                        <PlusCircle className="h-3.5 w-3.5" />
                        Add Seats
                      </button>

                      <button
                        type="button"
                        onClick={() => setPauseTarget(ev)}
                        className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold ${
                          isPaused
                            ? "border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
                            : "border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100"
                        }`}
                      >
                        {isPaused ? (
                          <>
                            <PlayCircle className="h-3.5 w-3.5" />
                            Resume Bookings
                          </>
                        ) : (
                          <>
                            <PauseCircle className="h-3.5 w-3.5" />
                            Pause Bookings
                          </>
                        )}
                      </button>

                      <button
                        type="button"
                        onClick={() => setBulkCancelTarget(ev)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                      >
                        <Ban className="h-3.5 w-3.5" />
                        Cancel All Bookings &amp; Refund
                      </button>

                      <button
                        type="button"
                        onClick={() => setDeleteTarget(ev)}
                        className="ml-auto inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete Event
                      </button>
                    </>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {formModalOpen && (
        <AdminEventFormModal
          initialEvent={editingEvent}
          onClose={() => {
            setFormModalOpen(false);
            setEditingEvent(null);
          }}
          onSave={handleSaveEvent}
        />
      )}

      {addSeatsTarget && (
        <AdminAddSeatsModal
          event={addSeatsTarget}
          onClose={() => setAddSeatsTarget(null)}
          onAdd={handleAddSeats}
        />
      )}

      {bookingsTarget && (
        <AdminEventBookingsModal
          event={bookingsTarget}
          onClose={() => setBookingsTarget(null)}
          onUpdated={loadEvents}
        />
      )}

      <ConfirmDialog
        open={Boolean(pauseTarget)}
        title={
          pauseTarget?.is_booking_paused
            ? "Resume Event Bookings?"
            : "Pause Event Bookings?"
        }
        message={
          pauseTarget
            ? pauseTarget.is_booking_paused
              ? `Resume ticket bookings for "${pauseTarget.name}"? Users will be able to purchase available seats again.`
              : `Pause ticket bookings for "${pauseTarget.name}"? Users will not be able to place new bookings until you resume them (existing bookings can still be cancelled).`
            : ""
        }
        confirmLabel={
          pauseTarget?.is_booking_paused ? "Yes, Resume Bookings" : "Yes, Pause Bookings"
        }
        confirmVariant={pauseTarget?.is_booking_paused ? "success" : "warning"}
        loading={actionLoading}
        onConfirm={confirmToggleBookingPause}
        onCancel={() => setPauseTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(bulkCancelTarget)}
        title="Cancel All Bookings & Initiate Refunds?"
        message={
          bulkCancelTarget
            ? `This single-click action will cancel every confirmed booking for "${bulkCancelTarget.name}", restore all seats, and initiate refunds for every paid booking.`
            : ""
        }
        confirmLabel="Cancel All & Refund"
        confirmVariant="warning"
        loading={actionLoading}
        onConfirm={confirmBulkCancel}
        onCancel={() => setBulkCancelTarget(null)}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Soft-Delete Event?"
        message={
          deleteTarget
            ? `Soft-delete "${deleteTarget.name}" (${deleteTarget.event_code})? Note: If any confirmed bookings remain, deletion will be blocked until you run "Cancel All Bookings & Refund".`
            : ""
        }
        confirmLabel="Soft-Delete Event"
        loading={actionLoading}
        onConfirm={confirmDeleteEvent}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
