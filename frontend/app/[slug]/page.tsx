"use client";
import { useParams } from "next/navigation";
import DashboardView from "@/components/DashboardView";
import { DASHBOARDS } from "@/components/Nav";

export default function DashboardPage() {
  const { slug } = useParams<{ slug: string }>();
  if (!DASHBOARDS.some((d) => d.slug === slug)) return <div className="muted">Unknown page.</div>;
  return <DashboardView slug={slug} />;
}
