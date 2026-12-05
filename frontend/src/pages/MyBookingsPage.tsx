export function MyBookingsPage() {
  return (
    <section className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          My Bookings
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Look up your bookings by phone number or cancel an upcoming booking.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <p className="text-sm text-slate-500">
          Phone number lookup form and booking cards will render here.
        </p>
      </div>
    </section>
  );
}

