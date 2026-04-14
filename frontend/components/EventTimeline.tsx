type EventAction = "read_file" | "write_file" | "run_command" | "llm_call";
type EventStatus = "success" | "failure";

type EventMetadata = {
	file?: string | null;
	status?: EventStatus;
};

export type SessionEvent = {
	session_id: string;
	timestamp: number;
	step: number;
	action: EventAction;
	input?: string;
	output?: string;
	metadata?: EventMetadata;
};

type EventTimelineProps = {
	events: SessionEvent[];
};

const ACTION_LABELS: Record<EventAction, string> = {
	read_file: "read file",
	write_file: "write file",
	run_command: "run command",
	llm_call: "llm call",
};

function formatTimestamp(timestamp: number): string {
	const date = new Date(timestamp * 1000);
	if (Number.isNaN(date.getTime())) return "-";
	return date.toLocaleTimeString([], {
		hour: "2-digit",
		minute: "2-digit",
		second: "2-digit",
	});
}

export default function EventTimeline({ events }: EventTimelineProps) {
	if (events.length === 0) {
		return <p className="text-sm text-gray-400">No events available.</p>;
	}

	return (
		<div className="space-y-2">
			{events.map((event) => {
				const status = event.metadata?.status ?? "success";
				const failed = status === "failure";

				return (
					<div
						key={`${event.step}-${event.timestamp}`}
						className={`rounded-xl border p-3 text-sm ${
							failed ? "border-red-200 bg-red-50" : "border-gray-100 bg-white"
						}`}
					>
						<div className="flex items-center gap-3">
							<span className="w-8 text-gray-400">#{event.step}</span>
							<code className="rounded bg-gray-100 px-1 text-xs">{ACTION_LABELS[event.action]}</code>
							<span className="text-xs text-gray-400">{formatTimestamp(event.timestamp)}</span>
							<span
								className={`ml-auto text-xs font-medium ${
									failed ? "text-red-600" : "text-green-600"
								}`}
							>
								{status}
							</span>
						</div>

						{event.input ? (
							<p className="mt-2 truncate text-gray-700">Input: {event.input}</p>
						) : null}

						{event.output ? (
							<p className="mt-1 truncate text-xs text-gray-500">Output: {event.output}</p>
						) : null}

						{event.metadata?.file ? (
							<p className="mt-1 text-xs text-gray-500">file: {event.metadata.file}</p>
						) : null}
					</div>
				);
			})}
		</div>
	);
}
