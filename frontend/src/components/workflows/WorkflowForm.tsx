import { useState } from "react";
import { Loader2, Send } from "lucide-react";
import { useSubmitWorkflow } from "../../hooks/useWorkflows";

export function WorkflowForm() {
  const [url, setUrl] = useState("");
  const [workflowType, setWorkflowType] = useState("job_search");
  const submitMutation = useSubmitWorkflow();

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!url.trim()) {
      return;
    }
    submitMutation.mutate(
      { url: url.trim(), workflowType },
      {
        onSuccess: () => setUrl(""),
      },
    );
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border border-border bg-card p-5"
    >
      <h3 className="mb-4 text-sm font-medium text-slate-300">Submit Workflow</h3>
      <div className="flex flex-col gap-4 md:flex-row md:items-end">
        <div className="flex-1">
          <label
            htmlFor="workflow-url"
            className="mb-1.5 block text-xs text-slate-400"
          >
            URL
          </label>
          <input
            id="workflow-url"
            type="url"
            required
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://example.com/jobs"
            className="w-full rounded-lg border border-border bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-primary"
          />
        </div>
        <div className="md:w-48">
          <label
            htmlFor="workflow-type"
            className="mb-1.5 block text-xs text-slate-400"
          >
            Workflow Type
          </label>
          <select
            id="workflow-type"
            value={workflowType}
            onChange={(e) => setWorkflowType(e.target.value)}
            className="w-full rounded-lg border border-border bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-primary"
          >
            <option value="job_search">job_search</option>
          </select>
        </div>
        <button
          type="submit"
          disabled={submitMutation.isPending}
          className="flex items-center justify-center gap-2 rounded-lg bg-primary px-5 py-2 text-sm font-medium text-slate-900 transition hover:bg-teal-400 disabled:opacity-50"
        >
          {submitMutation.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Send className="h-4 w-4" />
          )}
          Submit
        </button>
      </div>
      {submitMutation.isError && (
        <p className="mt-3 text-sm text-red-400">
          Failed to submit workflow. Check backend connection.
        </p>
      )}
      {submitMutation.isSuccess && (
        <p className="mt-3 text-sm text-green-400">
          Workflow queued: {submitMutation.data.job_id}
        </p>
      )}
    </form>
  );
}
