"use client";

import * as React from "react";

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
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";

import type { Region } from "@/lib/types";

export interface HistoryPickerValue {
  region: string;
  start: string; // YYYY-MM-DD or "" for "no filter"
  end: string;
  resolution: "hour" | "day";
}

interface HistoryPickerProps {
  regions: Region[];
  value: HistoryPickerValue;
  loading: boolean;
  onSubmit: (value: HistoryPickerValue) => void;
}

/**
 * Fully controlled picker. The parent owns the committed value AND the
 * draft state — nothing lives inside the picker, so programmatic updates
 * (e.g. seeding to the dataset's actual end date after a probe fetch)
 * flow through without having to re-mount via a key.
 */
export function HistoryPicker({
  regions,
  value,
  loading,
  onSubmit,
}: HistoryPickerProps) {
  const [draft, setDraft] = React.useState<HistoryPickerValue>(value);

  // Keep the local draft in sync with the parent value whenever the
  // parent updates it from outside (first-load auto-seed, Jump-to-latest).
  React.useEffect(() => {
    setDraft(value);
  }, [value]);

  function set<K extends keyof HistoryPickerValue>(
    key: K,
    v: HistoryPickerValue[K],
  ) {
    setDraft((prev) => ({ ...prev, [key]: v }));
  }

  const regionOptions = regions.filter((r) => r.has_data);

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(draft);
      }}
      className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 items-end"
    >
      <div className="space-y-1.5">
        <Label htmlFor="region">Region</Label>
        <Select
          value={draft.region}
          onValueChange={(v) => set("region", v)}
        >
          <SelectTrigger id="region">
            <SelectValue placeholder="Pick a region" />
          </SelectTrigger>
          <SelectContent>
            {regionOptions.length === 0 && (
              <SelectItem value="columbus" disabled>
                No regions with data yet
              </SelectItem>
            )}
            {regionOptions.map((r) => (
              <SelectItem key={r.id} value={r.id}>
                {r.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="start">Start</Label>
        <Input
          id="start"
          type="date"
          value={draft.start}
          max={draft.end || undefined}
          onChange={(e) => set("start", e.target.value)}
        />
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="end">End</Label>
        <Input
          id="end"
          type="date"
          value={draft.end}
          min={draft.start || undefined}
          onChange={(e) => set("end", e.target.value)}
        />
      </div>

      <div className="space-y-1.5">
        <Label>Resolution</Label>
        <Tabs
          value={draft.resolution}
          onValueChange={(v) =>
            set("resolution", v as "hour" | "day")
          }
        >
          <TabsList className="grid grid-cols-2 w-full">
            <TabsTrigger value="hour">Hour</TabsTrigger>
            <TabsTrigger value="day">Day</TabsTrigger>
          </TabsList>
        </Tabs>
      </div>

      <Button
        type="submit"
        disabled={loading || regionOptions.length === 0}
        className="w-full lg:w-auto"
      >
        {loading ? "Loading..." : "Load"}
      </Button>
    </form>
  );
}
