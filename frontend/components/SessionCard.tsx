import Link from "next/link";

type SessionStatus = "healthy" | "looping" | "drifting" | "failing";

type SessionMetrics = {
	total_steps: number;
	success_count: number;
	failure_count: number;
	success_rate: number;
	action_distribution: Record<string, number>;
};

type SessionIssue = {
	type: "loop" | "drift" | "failure";
	detected?: boolean;
	confidence?: number;
	detail?: string;
};

export type SessionSummary = {
	session_id: string;
	event_count?: number;
	status: SessionStatus;
	metrics?: SessionMetrics;
	issues?: SessionIssue[];
	summary?: string;
};

type SessionCardProps = {
	session: SessionSummary;
	href?: string;
};

const STATUS_BADGE_CLASS: Record<SessionStatus, string> = {
	healthy: "bg-green-100 text-green-800",
	looping: "bg-yellow-100 text-yellow-800",
	drifting: "bg-blue-100 text-blue-800",
	failing: "bg-red-100 text-red-800",
};

export default function SessionCard({ session, href }: SessionCardProps) {
	const successRate = session.metrics?.success_rate ?? 0;
	const totalSteps = session.metrics?.total_steps ?? session.event_count ?? 0;
	const issueCount = session.issues?.length ?? 0;
	const target = href ?? `/sessions/${session.session_id}`;

	return (
		<Link
			href={target}
			className="block rounded-xl border border-gray-200 bg-white p-4 transition hover:border-gray-300 hover:bg-gray-50"
		>
			<div className="flex items-center justify-between gap-3">
				<p className="break-all text-base font-semibold text-gray-900">{session.session_id}</p>
				<span
					className={`rounded-full px-2 py-1 text-xs font-medium capitalize ${STATUS_BADGE_CLASS[session.status]}`}
				>
					{session.status}
				</span>
			</div>

			<div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-gray-500">
				<span>{totalSteps} steps</span>
				<span>{Math.round(successRate * 100)}% success</span>
				<span>{issueCount} issues</span>
			</div>

			{session.summary ? (
				<p className="mt-3 text-sm text-gray-600 line-clamp-2">{session.summary}</p>
			) : null}
		</Link>
	);
}
