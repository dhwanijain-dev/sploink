"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import EventTimeline, { SessionEvent } from "@/components/EventTimeline";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

type SessionIssue = {
  type: "loop" | "drift" | "failure";
  confidence?: number;
  detail?: string;
};

type SessionDetailData = {
  session_id: string;
  status: "healthy" | "looping" | "drifting" | "failing";
  issues: SessionIssue[];
  events: SessionEvent[];
  summary?: string;
  insights?: string[];
};

export default function SessionDetail() {
  const params = useParams<{ id: string }>();
  const sessionId = params?.id;
  const [data, setData] = useState<SessionDetailData | null>(null);
  const [lastUpdated, setLastUpdated] = useState<number | null>(null);
  const [fetchError, setFetchError] = useState<string | null>(null);

  useEffect(() => {
    if (!sessionId) {
      setFetchError("Missing session id in route");
      return;
    }

    const poll = () =>
      fetch(`${API_BASE_URL}/sessions/${sessionId}`)
        .then((r) => {
          if (!r.ok) {
            throw new Error(`Failed to load session (${r.status})`);
          }
          return r.json();
        })
        .then((sessionData) => {
          setData(sessionData);
          setLastUpdated(Date.now());
          setFetchError(null);
        })
        .catch((error: unknown) => {
          setFetchError(error instanceof Error ? error.message : "Unable to connect to backend API");
        });

    poll();
    const interval = setInterval(poll, 2000);
    return () => clearInterval(interval);
  }, [sessionId]);

  if (fetchError && !data) {
    return (
      <div className="p-8 text-sm text-red-700">
        Backend connection issue: {fetchError}. Start API at {API_BASE_URL}.
      </div>
    );
  }

  if (!data) return <div className="p-8">Loading...</div>;

  return (
    <main className="p-8 max-w-3xl mx-auto">
      <h1 className="text-xl font-medium mb-1">Session: <code>{data.session_id}</code></h1>
      <p className="text-sm text-gray-500">Status: <strong>{data.status}</strong></p>
      <p className="mb-6 text-xs text-gray-400">
        Auto-refreshing every 2s
        {lastUpdated ? ` · Last update ${new Date(lastUpdated).toLocaleTimeString()}` : ""}
      </p>

      <section className="mb-6 rounded-xl border border-gray-200 bg-white p-4">
        <h2 className="text-base font-medium mb-2">Summarized insights</h2>
        <p className="text-sm text-gray-700">{data.summary ?? "No summary available yet."}</p>
        {(data.insights?.length ?? 0) > 0 ? (
          <ul className="mt-3 space-y-1 text-sm text-gray-600">
            {data.insights!.map((insight, idx) => (
              <li key={idx}>• {insight}</li>
            ))}
          </ul>
        ) : null}
      </section>

      {data.issues?.length > 0 && (
        <section className="mb-6 rounded-xl border border-amber-200 bg-amber-50 p-4">
          <h2 className="text-base font-medium mb-3">Detected issues</h2>
          {data.issues.map((issue, i) => (
            <div key={i} className="border-l-4 border-amber-400 pl-3 mb-3">
              <p className="font-medium capitalize">{issue.type}</p>
              <p className="text-sm text-gray-600">{issue.detail}</p>
              <p className="text-xs text-gray-400">Confidence: {Math.round((issue.confidence ?? 0) * 100)}%</p>
            </div>
          ))}
        </section>
      )}

      <section>
        <h2 className="text-base font-medium mb-3">Event timeline</h2>
        <EventTimeline events={data.events ?? []} />
      </section>
    </main>
  );
}