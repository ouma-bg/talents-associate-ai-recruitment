import { useEffect, useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { getGooglePortalAuthUrl } from "../services/portal";

export function PortalLoginPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("access_token");
  const email = searchParams.get("email");
  const candidateId = searchParams.get("candidate_id");

  useEffect(() => {
    if (token) {
      localStorage.setItem("portal_access_token", token);
    }
    if (candidateId) {
      localStorage.setItem("portal_candidate_id", candidateId);
    }
  }, [candidateId, token]);

  const googleAuthUrl = useMemo(() => getGooglePortalAuthUrl(), []);

  return (
    <main className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <section className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <p className="text-sm font-semibold uppercase text-[#1D6EEA]">Candidate portal</p>
        <h1 className="mt-3 text-3xl font-semibold text-[#0B1F3A]">Candidate login</h1>
        <p className="mt-3 text-sm leading-6 text-slate-600">
          Sign in with Google to create or access your candidate profile.
        </p>

        {token ? (
          <div className="mt-6 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
            Signed in{email ? ` as ${email}` : ""}. Your portal token has been saved in this browser.
          </div>
        ) : null}

        <a
          className="mt-6 inline-flex w-full items-center justify-center rounded-lg border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-[#0B1F3A] shadow-sm hover:border-[#1D6EEA] hover:text-[#1D6EEA] sm:w-auto"
          href={googleAuthUrl}
        >
          Se connecter avec Google
        </a>

        <div className="mt-5 flex flex-wrap gap-4 text-sm">
          <Link className="font-semibold text-[#1D6EEA]" to="/portal/jobs">
            Browse jobs
          </Link>
          <Link className="font-semibold text-[#1D6EEA]" to="/portal/status">
            Track application
          </Link>
        </div>
      </section>
    </main>
  );
}
