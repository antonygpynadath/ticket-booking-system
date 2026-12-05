export function AdminPage() {
  return (
    <section className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Theatre Admin
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Create and manage scheduled shows for each theatre.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <p className="text-sm text-slate-500">
          Show creation form and theatre schedule list will render here.
        </p>
      </div>
    </section>
  );
}

