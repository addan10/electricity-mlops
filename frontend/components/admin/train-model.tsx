"use client";

import * as React from "react";
import {
  CheckCircle2,
  Clock,
  Cpu,
  GitBranch,
  Loader2,
  Play,
  Settings2,
  XCircle,
} from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { toast } from "@/components/ui/toast";

import {
  ApiError,
  adminTrainGet,
  adminTrainList,
  adminTrainStart,
  listRegions,
  type TrainingJob,
  type TrainingJobStatus,
} from "@/lib/api";
import type { Region } from "@/lib/types";

export function TrainModel() {
  const [regions, setRegions] = React.useState<Region[]>([]);
  const [region, setRegion] = React.useState<string>("columbus");
  const [epochs, setEpochs] = React.useState<number>(5);
  const [learningRate, setLearningRate] = React.useState<number>(0.0001);
  const [batchSize, setBatchSize] = React.useState<number>(32);

  const [jobs, setJobs] = React.useState<TrainingJob[]>([]);
  const [activeJob, setActiveJob] = React.useState<TrainingJob | null>(null);
  const [starting, setStarting] = React.useState(false);
  const [loading, setLoading] = React.useState(true);

  const loadJobs = React.useCallback(async () => {
    try {
      const r = await adminTrainList();
      setJobs(r.items);
      // Latch onto any in-flight job so the live panel shows automatically
      // when the admin reopens the page.
      const live = r.items.find(
        (j) => j.status === "queued" || j.status === "running",
      );
      if (live) setActiveJob(live);
    } catch (e) {
      if (e instanceof ApiError) {
        toast.error(e.message);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const rs = await listRegions();
        if (!cancelled) setRegions(rs.items);
      } catch {
        // non-fatal
      }
    })();
    void loadJobs();
    return () => {
      cancelled = true;
    };
  }, [loadJobs]);

  // Poll the active job every 1.5s until it reaches a terminal state.
  React.useEffect(() => {
    if (!activeJob) return;
    if (
      activeJob.status === "completed" ||
      activeJob.status === "failed" ||
      activeJob.status === "cancelled"
    ) {
      // Terminal: refresh the history once so the table reflects it.
      void loadJobs();
      return;
    }
    const t = setInterval(async () => {
      try {
        const r = await adminTrainGet(activeJob.id);
        setActiveJob(r.job);
      } catch {
        clearInterval(t);
      }
    }, 1500);
    return () => clearInterval(t);
  }, [activeJob, loadJobs]);

  async function startTraining() {
    setStarting(true);
    try {
      const r = await adminTrainStart({
        region,
        epochs,
        learning_rate: learningRate,
        batch_size: batchSize,
      });
      setActiveJob(r.job);
      toast.success("Training started.");
      await loadJobs();
    } catch (e) {
      if (e instanceof ApiError) {
        if (e.code === "training_busy") {
          toast.error("Another training job is still running.");
        } else {
          toast.error(e.message);
        }
      } else {
        toast.error("Could not start training.");
      }
    } finally {
      setStarting(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Launcher */}
      <section className="bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-6">
        <div className="flex items-center gap-2">
          <Settings2 className="h-5 w-5 text-[color:var(--color-brand-500)]" />
          <h2 className="text-lg font-semibold">Start a new training run</h2>
        </div>
        <p className="mt-1 text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)] max-w-2xl">
          Choose a region and hyperparameters. The server records the job,
          streams progress and writes a checkpoint when it finishes.
        </p>

        <div className="mt-5 grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1.5">
            <Label htmlFor="train-region">Region</Label>
            <Select value={region} onValueChange={setRegion}>
              <SelectTrigger id="train-region">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {regions.length === 0 ? (
                  <SelectItem value="columbus">Columbus</SelectItem>
                ) : (
                  regions.map((r) => (
                    <SelectItem key={r.id} value={r.id}>
                      {r.name}
                    </SelectItem>
                  ))
                )}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="train-epochs">Epochs</Label>
            <Input
              id="train-epochs"
              type="number"
              min={1}
              max={200}
              value={epochs}
              onChange={(e) => setEpochs(Number(e.target.value) || 1)}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="train-lr">Learning rate</Label>
            <Input
              id="train-lr"
              type="number"
              step="0.0001"
              min={0.00001}
              max={1}
              value={learningRate}
              onChange={(e) =>
                setLearningRate(Number(e.target.value) || 0.0001)
              }
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="train-bs">Batch size</Label>
            <Input
              id="train-bs"
              type="number"
              min={1}
              max={1024}
              value={batchSize}
              onChange={(e) => setBatchSize(Number(e.target.value) || 32)}
            />
          </div>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-3">
          <Button
            onClick={startTraining}
            disabled={starting || activeJob?.status === "running"}
            className="gap-2"
          >
            {starting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            {starting ? "Queuing..." : "Start training"}
          </Button>
          <span className="text-xs text-[color:var(--color-neutral-500)]">
            Only one job can run at a time.
          </span>
        </div>
      </section>

      {/* Live job panel */}
      {activeJob && (
        <LiveJobPanel job={activeJob} />
      )}

      {/* History */}
      <section className="bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-6">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Training history</h2>
          <Button
            type="button"
            variant="outline"
            onClick={loadJobs}
            className="h-8 px-3 text-xs"
          >
            Refresh
          </Button>
        </div>

        {loading ? (
          <div className="mt-4 space-y-2">
            <Skeleton className="h-10" />
            <Skeleton className="h-10" />
            <Skeleton className="h-10" />
          </div>
        ) : jobs.length === 0 ? (
          <p className="mt-4 text-sm text-[color:var(--color-neutral-500)]">
            No training runs recorded yet.
          </p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)] border-b border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]">
                  <th className="py-2 pr-4">Started</th>
                  <th className="py-2 pr-4">Region</th>
                  <th className="py-2 pr-4">Epochs</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">MAPE 1h</th>
                  <th className="py-2 pr-4">Duration</th>
                  <th className="py-2 text-right">View</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => (
                  <tr
                    key={j.id}
                    className="border-b border-[color:var(--color-neutral-100)] dark:border-[color:var(--color-neutral-800)] last:border-0"
                  >
                    <td className="py-3 pr-4 text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
                      {fmt(j.created_at)}
                    </td>
                    <td className="py-3 pr-4 capitalize font-medium">
                      {j.region}
                    </td>
                    <td className="py-3 pr-4 tabular-nums">
                      {j.hyperparameters?.epochs ?? "-"}
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={j.status} />
                    </td>
                    <td className="py-3 pr-4 tabular-nums">
                      {typeof j.metrics?.mape_1h === "number"
                        ? `${j.metrics.mape_1h.toFixed(2)}%`
                        : "-"}
                    </td>
                    <td className="py-3 pr-4 text-xs text-[color:var(--color-neutral-500)]">
                      {duration(j.started_at, j.completed_at)}
                    </td>
                    <td className="py-3 text-right">
                      <Button
                        type="button"
                        variant="outline"
                        onClick={() => setActiveJob(j)}
                        className="h-8 px-3 text-xs"
                      >
                        Open
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Live job panel
// ---------------------------------------------------------------------------

function LiveJobPanel({ job }: { job: TrainingJob }) {
  const pct = Math.round(job.progress * 100);
  const isActive = job.status === "running" || job.status === "queued";
  const isDone = job.status === "completed";

  return (
    <section className="bg-white dark:bg-[color:var(--color-neutral-900)] rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Cpu className="h-5 w-5 text-[color:var(--color-brand-500)]" />
            <h2 className="text-lg font-semibold">Live training job</h2>
            <StatusBadge status={job.status} />
          </div>
          <p className="mt-1 text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
            Region <span className="font-medium capitalize">{job.region}</span>
            {" · "}
            {job.hyperparameters?.epochs ?? "?"} epochs
            {" · "}
            lr {job.hyperparameters?.learning_rate ?? "?"}
          </p>
        </div>
        <div className="text-right">
          <div className="text-xs text-[color:var(--color-neutral-500)]">
            Job id
          </div>
          <code className="text-xs font-mono">{job.id}</code>
        </div>
      </div>

      {/* Progress bar */}
      <div className="mt-5">
        <div className="flex items-center justify-between text-xs mb-1.5">
          <span className="text-[color:var(--color-neutral-500)]">{job.message}</span>
          <span className="tabular-nums font-medium">{pct}%</span>
        </div>
        <div className="h-2.5 rounded-full bg-[color:var(--color-neutral-100)] dark:bg-[color:var(--color-neutral-800)] overflow-hidden">
          <div
            className={`h-full transition-all duration-500 ${
              isDone
                ? "bg-[color:var(--color-success-500)]"
                : job.status === "failed"
                  ? "bg-[color:var(--color-danger-500)]"
                  : "bg-[color:var(--color-brand-500)]"
            }`}
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      {/* Metrics */}
      {Object.keys(job.metrics ?? {}).length > 0 && (
        <div className="mt-5 grid gap-3 grid-cols-2 sm:grid-cols-4">
          <MetricChip
            label="MAPE 1h"
            value={
              typeof job.metrics.mape_1h === "number"
                ? `${job.metrics.mape_1h.toFixed(2)}%`
                : "-"
            }
          />
          <MetricChip
            label="MAPE 30h"
            value={
              typeof job.metrics.mape_30h === "number"
                ? `${job.metrics.mape_30h.toFixed(2)}%`
                : "-"
            }
          />
          <MetricChip
            label="MAE"
            value={
              typeof job.metrics.mae_mw === "number"
                ? `${job.metrics.mae_mw.toFixed(1)} MW`
                : "-"
            }
          />
          <MetricChip
            label="Epochs run"
            value={String(job.metrics.epochs_run ?? "-")}
          />
        </div>
      )}

      {/* Log window */}
      <div className="mt-5">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[color:var(--color-neutral-500)] mb-2">
          <GitBranch className="h-3.5 w-3.5" />
          Training log
          {isActive && (
            <Loader2 className="h-3 w-3 animate-spin text-[color:var(--color-brand-500)]" />
          )}
        </div>
        <div className="max-h-64 overflow-y-auto rounded-md border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] bg-[color:var(--color-neutral-950)] text-[color:var(--color-neutral-100)] font-mono text-xs p-3 space-y-1">
          {job.log.length === 0 ? (
            <p className="text-[color:var(--color-neutral-500)]">
              Waiting for log output...
            </p>
          ) : (
            job.log.map((line, i) => (
              <p key={i} className="whitespace-pre-wrap break-all">
                {line}
              </p>
            ))
          )}
        </div>
      </div>

      {job.status === "failed" && (
        <Alert variant="destructive" className="mt-4">
          <AlertTitle>Training failed</AlertTitle>
          <AlertDescription>
            {job.message || "An unknown error stopped the run."}
          </AlertDescription>
        </Alert>
      )}
    </section>
  );
}

function MetricChip({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-3">
      <p className="text-[10px] font-semibold uppercase tracking-wider text-[color:var(--color-neutral-500)]">
        {label}
      </p>
      <p className="mt-1 text-lg font-semibold tabular-nums">{value}</p>
    </div>
  );
}

function StatusBadge({ status }: { status: TrainingJobStatus }) {
  const map: Record<TrainingJobStatus, { label: string; variant?: "outline" | "secondary" | "destructive"; icon?: React.ReactNode; className?: string }> = {
    queued: {
      label: "Queued",
      variant: "outline",
      icon: <Clock className="h-3 w-3" />,
    },
    running: {
      label: "Running",
      variant: "secondary",
      icon: <Loader2 className="h-3 w-3 animate-spin" />,
      className:
        "bg-[color:var(--color-brand-500)]/10 text-[color:var(--color-brand-500)] border-[color:var(--color-brand-500)]/30",
    },
    completed: {
      label: "Completed",
      variant: "secondary",
      icon: <CheckCircle2 className="h-3 w-3" />,
      className:
        "bg-[color:var(--color-success-500)]/15 text-[color:var(--color-success-500)] border-[color:var(--color-success-500)]/30",
    },
    failed: {
      label: "Failed",
      variant: "destructive",
      icon: <XCircle className="h-3 w-3" />,
    },
    cancelled: {
      label: "Cancelled",
      variant: "outline",
      icon: <XCircle className="h-3 w-3" />,
    },
  };
  const m = map[status];
  return (
    <Badge variant={m.variant} className={`inline-flex items-center gap-1 ${m.className ?? ""}`}>
      {m.icon}
      {m.label}
    </Badge>
  );
}

function fmt(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function duration(startIso: string | null, endIso: string | null): string {
  if (!startIso) return "-";
  const start = new Date(startIso).getTime();
  const end = endIso ? new Date(endIso).getTime() : Date.now();
  const ms = Math.max(0, end - start);
  const s = Math.round(ms / 1000);
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${m}m ${rem}s`;
}
