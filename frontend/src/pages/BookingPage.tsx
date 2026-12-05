import { useState } from "react";
import { useParams } from "react-router-dom";
import { TheatreList } from "../components/booking/TheatreList";
import type { Theatre } from "../types/theatre";

export function BookingPage() {
  const { showId } = useParams<{ showId?: string }>();
  const [selectedTheatre, setSelectedTheatre] = useState<Theatre | null>(null);

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Book Theatre Tickets
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Select a theatre, pick a showtime, and choose your seats.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-1">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
            Theatres
          </h2>
          <TheatreList
            selectedTheatreId={selectedTheatre?.id ?? null}
            onSelectTheatre={setSelectedTheatre}
          />
        </div>

        <div className="lg:col-span-2">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
            Shows &amp; Seats
          </h2>
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            {showId ? (
              <p className="text-sm text-slate-700">
                Selected show ID:{" "}
                <span className="font-mono font-semibold">{showId}</span>
              </p>
            ) : selectedTheatre ? (
              <p className="text-sm text-slate-700">
                Selected theatre:{" "}
                <span className="font-semibold">{selectedTheatre.name}</span>.
                Show list and seat map will render here.
              </p>
            ) : (
              <p className="text-sm text-slate-500">
                Select a theatre from the list to view available shows.
              </p>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
