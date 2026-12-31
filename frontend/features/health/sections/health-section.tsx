"use client";

import { HealthStatusPanel } from "../components/health-status";
import { useHealth } from "../hooks/use-health";

export function HealthSection() {
  const { status, isFetching, checkAgain } = useHealth();

  return <HealthStatusPanel status={status} isFetching={isFetching} onCheckAgain={checkAgain} />;
}
