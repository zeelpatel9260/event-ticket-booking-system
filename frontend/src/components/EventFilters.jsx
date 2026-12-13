import { RotateCcw, Search } from "lucide-react";

const CATEGORIES = ["", "concert", "conference", "sports", "theatre"];

export default function EventFilters({ filters, onChange, onSearch, onReset, loading }) {
  function updateField(field, value) {
    onChange({ ...filters, [field]: value });
  }

  function handleSubmit(e) {
    e.preventDefault();
    onSearch();
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5"
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div className="lg:col-span-2">
          <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
            Event Name
          </label>
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={filters.name}
              onChange={(e) => updateField("name", e.target.value)}
              placeholder="Search concert, comedy, IPL..."
              className="w-full rounded-xl border border-slate-200 py-2 pr-3 pl-9 text-sm focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
            Venue / City
          </label>
          <input
            type="text"
            value={filters.venue}
            onChange={(e) => updateField("venue", e.target.value)}
            placeholder="Mumbai, Delhi..."
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
          />
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
            Category
          </label>
          <select
            value={filters.category}
            onChange={(e) => updateField("category", e.target.value)}
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm capitalize focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
          >
            {CATEGORIES.map((cat) => (
              <option key={cat || "all"} value={cat}>
                {cat ? cat : "All Categories"}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
            Min Price (₹)
          </label>
          <input
            type="number"
            min="0"
            value={filters.min_price}
            onChange={(e) => updateField("min_price", e.target.value)}
            placeholder="₹0"
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
          />
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
            Max Price (₹)
          </label>
          <input
            type="number"
            min="0"
            value={filters.max_price}
            onChange={(e) => updateField("max_price", e.target.value)}
            placeholder="₹25000"
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
          />
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-wrap gap-3">
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
              From Date
            </label>
            <input
              type="date"
              value={filters.start_date}
              onChange={(e) => updateField("start_date", e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
              To Date
            </label>
            <input
              type="date"
              value={filters.end_date}
              onChange={(e) => updateField("end_date", e.target.value)}
              className="rounded-xl border border-slate-200 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onReset}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
          >
            <RotateCcw className="h-4 w-4" />
            Reset
          </button>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
          >
            <Search className="h-4 w-4" />
            {loading ? "Searching..." : "Apply Filters"}
          </button>
        </div>
      </div>
    </form>
  );
}
