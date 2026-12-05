import { useEffect, useState } from "react";
import { getTheatres } from "../../api/theatres";
import { useFetchAPI } from "../../hooks/useFetchAPI";
import type { Theatre } from "../../types/theatre";

const PAGE_LIMIT_OPTIONS = [5, 10, 20, 50] as const;

interface TheatreListProps {
  selectedTheatreId?: Theatre["id"] | null;
  onSelectTheatre?: (theatre: Theatre) => void;
}

export function TheatreList({
  selectedTheatreId = null,
  onSelectTheatre,
}: TheatreListProps) {
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [page, setPage] = useState(1);
  const [limit, setLimit] = useState<number>(10);

  const { data, loading, error, execute } = useFetchAPI(getTheatres);

  useEffect(() => {
    if (search === debouncedSearch) {
      return;
    }

    const timer = window.setTimeout(() => {
      setDebouncedSearch(search);
      setPage(1);
    }, 300);

    return () => {
      window.clearTimeout(timer);
    };
  }, [search, debouncedSearch]);

  useEffect(() => {
    void execute({ search: debouncedSearch, page, limit });
  }, [execute, debouncedSearch, page, limit]);

  const theatres = data?.items ?? [];
  const totalPages = data?.totalPages ?? 1;
  const currentPage = data?.page ?? page;

  function handleLimitChange(newLimit: number) {
    setLimit(newLimit);
    setPage(1);
  }

  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex-1">
          <label htmlFor="theatre-search" className="sr-only">
            Search theatres by name
          </label>
          <input
            id="theatre-search"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search theatres by name..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
          />
        </div>

        <div className="flex items-center gap-2">
          <label
            htmlFor="theatre-page-limit"
            className="text-sm font-medium text-slate-600"
          >
            Per page
          </label>
          <select
            id="theatre-page-limit"
            value={limit}
            onChange={(e) => handleLimitChange(Number(e.target.value))}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
          >
            {PAGE_LIMIT_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          <span>{error}</span>
          <button
            type="button"
            onClick={() => void execute({ search: debouncedSearch, page, limit })}
            className="shrink-0 font-medium underline hover:text-red-800"
          >
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div className="py-8 text-center text-sm text-slate-500">
          Loading theatres...
        </div>
      ) : theatres.length === 0 ? (
        <div className="py-8 text-center text-sm text-slate-500">
          No theatres found.
        </div>
      ) : (
        <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
          {theatres.map((theatre) => {
            const isSelected = theatre.id === selectedTheatreId;
            return (
              <li key={theatre.id}>
                <button
                  type="button"
                  onClick={() => onSelectTheatre?.(theatre)}
                  aria-pressed={isSelected}
                  className={[
                    "w-full px-4 py-3 text-left text-sm font-medium transition-colors",
                    isSelected
                      ? "bg-indigo-50 text-indigo-700"
                      : "text-slate-800 hover:bg-slate-50",
                  ].join(" ")}
                >
                  {theatre.name}
                </button>
              </li>
            );
          })}
        </ul>
      )}

      <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-sm">
        <span className="text-slate-600">
          Page <span className="font-medium text-slate-900">{currentPage}</span> of{" "}
          <span className="font-medium text-slate-900">{totalPages}</span>
        </span>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={loading || currentPage <= 1}
            onClick={() => setPage((prev) => Math.max(1, prev - 1))}
            className="rounded-lg border border-slate-300 px-3 py-1.5 font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Previous
          </button>
          <button
            type="button"
            disabled={loading || currentPage >= totalPages}
            onClick={() => setPage((prev) => Math.min(totalPages, prev + 1))}
            className="rounded-lg border border-slate-300 px-3 py-1.5 font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}
