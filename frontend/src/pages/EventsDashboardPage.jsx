import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, RefreshCw, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { fetchUpcomingEvents, searchEvents } from "../api/events";
import BookTicketsModal from "../components/BookTicketsModal";
import EventCard from "../components/EventCard";
import EventFilters from "../components/EventFilters";
import { formatINR } from "../utils/currency";

const EMPTY_FILTERS = {
  name: "",
  venue: "",
  category: "",
  min_price: "",
  max_price: "",
  start_date: "",
  end_date: "",
};

export default function EventsDashboardPage() {
  const [events, setEvents] = useState([]);
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [hasActiveFilters, setHasActiveFilters] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedEvent, setSelectedEvent] = useState(null);
  const [bookingBanner, setBookingBanner] = useState(null);

  const loadAllUpcoming = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchUpcomingEvents();
      setEvents(data);
    } catch (err) {
      setError(err?.message || "Failed to load upcoming events.");
    } finally {
      setLoading(false);
    }
  }, []);

  const runSearch = useCallback(async (activeFilters) => {
    setLoading(true);
    setError("");
    try {
      const query = {
        name: activeFilters.name,
        venue: activeFilters.venue,
        category: activeFilters.category,
        min_price: activeFilters.min_price,
        max_price: activeFilters.max_price,
        start_date: activeFilters.start_date
          ? new Date(`${activeFilters.start_date}T00:00:00`).toISOString()
          : "",
        end_date: activeFilters.end_date
          ? new Date(`${activeFilters.end_date}T23:59:59`).toISOString()
          : "",
      };
      const data = await searchEvents(query);
      setEvents(data);
    } catch (err) {
      setError(err?.message || "Search failed.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAllUpcoming();
  }, [loadAllUpcoming]);

  useEffect(() => {
    function handleFocus() {
      if (hasActiveFilters) {
        runSearch(filters);
      } else {
        loadAllUpcoming();
      }
    }
    window.addEventListener("focus", handleFocus);
    return () => window.removeEventListener("focus", handleFocus);
  }, [filters, hasActiveFilters, loadAllUpcoming, runSearch]);

  function handleSearch() {
    setHasActiveFilters(true);
    runSearch(filters);
  }

  function handleReset() {
    setFilters(EMPTY_FILTERS);
    setHasActiveFilters(false);
    loadAllUpcoming();
  }

  function handleRefresh() {
    if (hasActiveFilters) {
      runSearch(filters);
    } else {
      loadAllUpcoming();
    }
  }

  function handleBooked(booking) {
    setSelectedEvent(null);
    setBookingBanner(booking);
    handleRefresh();
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Hero Header */}
      <div className="mb-6 rounded-3xl bg-gradient-to-r from-indigo-700 via-indigo-600 to-violet-600 p-6 text-white shadow-md sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold tracking-wide uppercase">
              <Sparkles className="h-3.5 w-3.5" />
              Live Events Across India
            </span>
            <h1 className="mt-3 text-2xl font-extrabold tracking-tight sm:text-3xl">
              Discover Upcoming Concerts, Sports &amp; Shows
            </h1>
            <p className="mt-1.5 max-w-2xl text-sm text-indigo-100">
              Choose multiple seating sections, view real-time ticket availability, and complete your
              booking in seconds.
            </p>
          </div>
          <button
            type="button"
            onClick={handleRefresh}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white/15 px-4 py-2 text-sm font-semibold text-white transition hover:bg-white/25"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </div>

      {bookingBanner && (
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />
            <span>
              Booking confirmed! <strong>{bookingBanner.tickets} ticket(s)</strong> booked for{" "}
              <strong>{formatINR(bookingBanner.total_price)}</strong>.
            </span>
          </div>
          <Link
            to="/my-bookings"
            className="font-semibold text-emerald-700 underline hover:text-emerald-900"
          >
            View My Bookings
          </Link>
        </div>
      )}

      <EventFilters
        filters={filters}
        onChange={setFilters}
        onSearch={handleSearch}
        onReset={handleReset}
        loading={loading}
      />

      {error && (
        <div className="mt-6 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-72 animate-pulse rounded-2xl bg-slate-200" />
          ))}
        </div>
      ) : events.length === 0 ? (
        <div className="mt-12 rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <p className="text-base font-semibold text-slate-700">No upcoming events matched.</p>
          <p className="mt-1 text-sm text-slate-500">
            Try clearing your filters or check back soon for newly listed events.
          </p>
        </div>
      ) : (
        <div className="mt-6 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {events.map((event) => (
            <EventCard key={event.id} event={event} onBook={setSelectedEvent} />
          ))}
        </div>
      )}

      {selectedEvent && (
        <BookTicketsModal
          event={selectedEvent}
          onClose={() => setSelectedEvent(null)}
          onBooked={handleBooked}
        />
      )}
    </div>
  );
}
