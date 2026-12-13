import { Calendar, Layers, MapPin, ShieldCheck, Ticket } from "lucide-react";
import { formatDateTimeIST, formatEventPriceRange, formatINR } from "../utils/currency";
import { getPolicyBadgeText } from "../utils/policy";

const CATEGORY_COLORS = {
  concert: "bg-purple-100 text-purple-800",
  sports: "bg-emerald-100 text-emerald-800",
  conference: "bg-sky-100 text-sky-800",
  theatre: "bg-amber-100 text-amber-800",
};

export default function EventCard({ event, onBook }) {
  const hasStarted = new Date(event.event_datetime) <= new Date();
  const isSoldOut = event.seats_available <= 0;
  const isPaused = Boolean(event.is_booking_paused);
  const isDisabled = hasStarted || isSoldOut || isPaused;

  const badgeClass =
    CATEGORY_COLORS[event.category?.toLowerCase()] || "bg-slate-100 text-slate-700";

  const sections = event.sections ?? [];

  return (
    <div className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:shadow-md">
      <div>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${badgeClass}`}
            >
              {event.category}
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
              <ShieldCheck className="h-3 w-3 text-indigo-500" />
              {getPolicyBadgeText(event.cancellation_policy)}
            </span>
          </div>
          <span className="font-mono text-xs text-slate-400">{event.event_code}</span>
        </div>

        <h3 className="mt-3 text-lg font-bold text-slate-900">{event.name}</h3>

        <div className="mt-2.5 space-y-1.5 text-sm text-slate-600">
          <p className="flex items-center gap-2">
            <MapPin className="h-4 w-4 shrink-0 text-indigo-500" />
            <span>{event.venue}</span>
          </p>
          <p className="flex items-center gap-2">
            <Calendar className="h-4 w-4 shrink-0 text-indigo-500" />
            <span>{formatDateTimeIST(event.event_datetime)}</span>
          </p>
        </div>

        {sections.length > 0 && (
          <div className="mt-3 rounded-xl bg-slate-50 p-2.5">
            <p className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              <Layers className="h-3.5 w-3.5 text-indigo-500" />
              {sections.length > 1 ? `${sections.length} Seating Sections` : "Seating Section"}
            </p>
            <div className="flex flex-wrap gap-1.5">
              {sections.map((sec) => (
                <span
                  key={sec.id}
                  title={sec.description || undefined}
                  className="rounded-lg border border-slate-200 bg-white px-2 py-0.5 text-xs text-slate-700"
                >
                  {sec.name}:{" "}
                  <strong className="text-slate-900">{formatINR(sec.ticket_price)}</strong>
                  <span className="ml-1 text-[11px] text-slate-500">
                    ({sec.seats_available} left)
                  </span>
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="mt-5 border-t border-slate-100 pt-4">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-xs text-slate-500">
              {sections.length > 1 ? "Price Range" : "Ticket Price"}
            </p>
            <p className="text-base font-bold text-slate-900">
              {formatEventPriceRange(event)}
            </p>
          </div>
          <div className="text-right">
            <p className="text-xs text-slate-500">Availability</p>
            {isSoldOut ? (
              <span className="inline-block rounded-md bg-rose-100 px-2 py-0.5 text-xs font-semibold text-rose-700">
                Sold Out
              </span>
            ) : hasStarted ? (
              <span className="inline-block rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600">
                Started
              </span>
            ) : isPaused ? (
              <span className="inline-block rounded-md bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800">
                Bookings Paused
              </span>
            ) : (
              <p className="text-sm font-semibold text-emerald-700">
                {event.seats_available} seats left
              </p>
            )}
          </div>
        </div>

        <button
          type="button"
          disabled={isDisabled}
          onClick={() => onBook(event)}
          className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
        >
          <Ticket className="h-4 w-4" />
          {isSoldOut
            ? "Sold Out"
            : hasStarted
              ? "Event Started"
              : isPaused
                ? "Bookings Paused"
                : "Book Tickets"}
        </button>
      </div>
    </div>
  );
}
