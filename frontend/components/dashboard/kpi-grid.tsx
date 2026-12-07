"use client";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { CountUp, Stagger } from "@/components/motion";

export function KpiGrid() {
  return (
    <Stagger className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
      <Card>
        <CardHeader>
          <CardDescription>1-hour MAPE (validation)</CardDescription>
          <CardTitle className="text-3xl">
            <CountUp value={2.25} />%
          </CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          Columbus hold-out, 1-hour ahead. Absolute MAE 8.9 MW on a ~2000 MW
          system. This scales with your own peak load.
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardDescription>30-hour MAPE (validation)</CardDescription>
          <CardTitle className="text-3xl">
            <CountUp value={9.52} />%
          </CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          Error grows roughly linearly across the 30-hour horizon.
          Absolute MAE 38.4 MW on Columbus.
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardDescription>Validation region</CardDescription>
          <CardTitle className="text-3xl">Columbus</CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          Used to train and benchmark. Same pipeline serves any private
          operator with &ge; 512 hours of continuous hourly load.
        </CardContent>
      </Card>
    </Stagger>
  );
}