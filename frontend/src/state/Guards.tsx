// UI route guards mirror the server's role checks (the server enforces them
// regardless — FR-LEN-07, SEC-06/07).
import { useRef, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router";

import type { Role } from "../api/types";
import { ErrorBanner, Loading, PageShell } from "../components/PageShell";
import { useAuth } from "./Auth";

export function homeFor(role: Role): string {
  return role === "lender_officer" ? "/lender/cases" : "/profiles";
}

export function RequireRole({ role, children }: { role: Role; children: ReactNode }) {
  const { me, loading, error, refresh } = useAuth();
  const { pathname, search } = useLocation();
  const wasIn = useRef(false); // pressed Log out: the next person starts at their own home, not on this page
  if (me) wasIn.current = true;
  if (loading) return <Loading />;
  if (error && !me) return <PageShell><ErrorBanner error={error} onRetry={() => void refresh().catch(() => window.location.reload())} /></PageShell>;
  if (!me) return <Navigate to={role === "lender_officer" ? "/lender/login" : "/login"} replace state={wasIn.current ? null : { from: pathname + search }} />;
  if (me.role !== role) return <Navigate to={homeFor(me.role)} replace />;
  return <>{children}</>;
}

/** Welcome/login/register: a logged-in user goes straight to their home. */
export function GuestOnly({ children }: { children: ReactNode }) {
  const { me, loading } = useAuth();
  if (loading) return <Loading />;
  if (me) return <Navigate to={homeFor(me.role)} replace />;
  return <>{children}</>;
}
