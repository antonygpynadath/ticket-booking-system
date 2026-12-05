import { Outlet, useNavigation } from "react-router-dom";
import { Navbar } from "./Navbar";

export function RootLayout() {
  const navigation = useNavigation();
  const isLoading = navigation.state === "loading";

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Navbar />

      {isLoading && (
        <div
          role="progressbar"
          aria-label="Loading page"
          className="h-0.5 w-full animate-pulse bg-indigo-600"
        />
      )}

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <Outlet />
      </main>
    </div>
  );
}

