"use client";

import * as React from "react";
import { CheckCircle2, XCircle } from "lucide-react";

import {
  Alert,
  AlertDescription,
  AlertTitle,
} from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

import { ApiError, adminSystem } from "@/lib/api";
import type { SystemInfoResponse } from "@/lib/types";

export function SystemStatus() {
  const [info, setInfo] = React.useState<SystemInfoResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await adminSystem();
        if (!cancelled) setInfo(res);
      } catch (e) {
        if (cancelled) return;
        setError(e instanceof ApiError ? e.message : "Failed to load system info.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) {
    return (
      <Alert variant="destructive">
        <AlertTitle>Could not load system status</AlertTitle>
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    );
  }

  if (loading || !info) {
    return (
      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-28" />
        ))}
      </div>
    );
  }

  return (
    <>
      <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
        <InfoCard title="Environment" value={info.environment} />
        <InfoCard title="Active region" value={info.active_region} />
        <InfoCard title="Active model" value={info.active_model} mono />
        <BoolCard title="Model loaded" value={info.model_loaded} />
        <BoolCard
          title="MongoDB"
          value={info.mongo_connected}
          subtitle={
            info.mongo_configured ? "configured" : "MONGO_URI is empty"
          }
        />
        <BoolCard
          title="JWT configured"
          value={info.jwt_enabled}
          subtitle={
            info.jwt_enabled
              ? "secrets set"
              : "set JWT_ACCESS_SECRET + JWT_REFRESH_SECRET"
          }
        />
      </div>

      <Alert className="mt-4">
        <AlertTitle>Reading this</AlertTitle>
        <AlertDescription>
          Everything green = server is ready to serve forecasts.
          A red dot means forecast requests will return 503 until it is fixed.
          Data reachable:{" "}
          <Badge variant={info.data_reachable ? "secondary" : "destructive"}>
            {info.data_reachable ? "yes" : "no"}
          </Badge>
        </AlertDescription>
      </Alert>
    </>
  );
}

function InfoCard({
  title,
  value,
  mono,
}: {
  title: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <Card>
      <CardHeader>
        <CardDescription>{title}</CardDescription>
        <CardTitle
          className={
            mono
              ? "font-mono text-sm break-all"
              : "text-lg"
          }
        >
          {value}
        </CardTitle>
      </CardHeader>
    </Card>
  );
}

function BoolCard({
  title,
  value,
  subtitle,
}: {
  title: string;
  value: boolean;
  subtitle?: string;
}) {
  return (
    <Card>
      <CardHeader>
        <CardDescription>{title}</CardDescription>
        <CardTitle className="flex items-center gap-2 text-lg">
          {value ? (
            <>
              <CheckCircle2 className="h-5 w-5 text-[color:var(--color-success-500)]" />
              <span>on</span>
            </>
          ) : (
            <>
              <XCircle className="h-5 w-5 text-[color:var(--color-danger-500)]" />
              <span>off</span>
            </>
          )}
        </CardTitle>
      </CardHeader>
      {subtitle && (
        <CardContent className="text-xs text-[color:var(--color-neutral-500)]">
          {subtitle}
        </CardContent>
      )}
    </Card>
  );
}