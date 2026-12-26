import Link from "next/link";

export default function Home() {
  return (
    <main className="min-h-screen grid place-items-center bg-slate-950 p-6">
      <section className="max-w-3xl text-center">
        <p className="font-semibold text-blue-400">MockMate AI</p>
        <h1 className="mt-4 text-4xl font-bold tracking-tight text-slate-100 sm:text-5xl">
          Prepare with evidence. Interview with confidence.
        </h1>
        <p className="mt-6 text-lg text-slate-400">
          Turn your resume and target role into focused interview practice, useful feedback, and a
          clear preparation plan.
        </p>
        <div className="mt-8 flex flex-col sm:flex-row justify-center gap-4">
          <Link
            href="/register"
            className="rounded-lg bg-blue-600 px-6 py-3 font-semibold text-white hover:bg-blue-700 transition-colors"
          >
            Create account
          </Link>
          <Link
            href="/login"
            className="rounded-lg border border-slate-700 px-6 py-3 font-semibold text-slate-200 hover:bg-slate-800 hover:text-white transition-colors"
          >
            Log in
          </Link>
        </div>
      </section>
    </main>
  );
}
