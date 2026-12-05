import { useParams } from "react-router-dom";

export function BookingPage() {
  const { showId } = useParams<{ showId?: string }>();

  return (
    <section className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Book Theatre Tickets
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Select a theatre, pick a showtime, and choose your seats.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        {showId ? (
          <p className="text-sm text-slate-700">
            Selected show ID: <span className="font-mono font-semibold">{showId}</span>
          </p>
        ) : (
          <p className="text-sm text-slate-500">
            Theatre picker, show list, seat map, and checkout panel will render here.
          </p>
        )}
      </div>
    </section>
  );
}

