"use client";
import { useEffect, useState } from "react";
import SessionCard, { SessionSummary } from "@/components/SessionCard";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export default function Home() {
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [lastUpdated, setLastUpdated] = useState<number | null>(null);
  const [fetchError, setFetchError] = useState<string | null>(null);

  useEffect(() => {
    const poll = () =>
      fetch(`${API_BASE_URL}/sessions`)
        .then((r) => {
          if (!r.ok) {
            throw new Error(`Failed to load sessions (${r.status})`);
          }
          return r.json();
        })
        .then((data) => {
          setSessions(data);
          setLastUpdated(Date.now());
          setFetchError(null);
        })
        .catch((error: unknown) => {
          setFetchError(error instanceof Error ? error.message : "Unable to connect to backend API");
        });
    poll();
    const t = setInterval(poll, 2000);
    return () => clearInterval(t);
  }, []);

  return (
    <main className="p-8 max-w-4xl mx-auto">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold text-zinc-100">Agent Sessions</h1>
        <p className="text-xs text-gray-500">
          Auto-refreshing every 2s
          {lastUpdated ? ` · Last update ${new Date(lastUpdated).toLocaleTimeString()}` : ""}
        </p>
      </div>

      <div className="space-y-3">
        {fetchError ? (
          <p className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            Backend connection issue: {fetchError}. Start API at {API_BASE_URL}.
          </p>
        ) : null}

        {sessions.map((session) => (
          <SessionCard key={session.session_id} session={session} />
        ))}
        {sessions.length === 0 && (
          <p className="text-gray-400">
            No sessions yet. Try `python agent.py --scenario burst --sessions 4 --mode interleaved`
          </p>
        )}
      </div>
    </main>
  );
}