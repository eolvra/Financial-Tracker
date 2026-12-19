"use client";
import { Panel } from "../Common";
import TimeSeriesChart from "../TimeSeriesChart";

export default function FedBalanceSheet() {
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Panel title="Policy rate">
        <TimeSeriesChart keys={["fed_funds_effective", "fed_target_upper", "fed_target_lower"]} defaultRange="20y" allowTransforms={false} height={250}
          labels={{ fed_funds_effective: "Effective fed funds", fed_target_upper: "Target upper", fed_target_lower: "Target lower" }} />
      </Panel>
      <Panel title="Federal Reserve balance sheet" note="Rising total assets = quantitative easing; falling = quantitative tightening. All three series are in millions of U.S. dollars (H.4.1, Wednesday levels).">
        <TimeSeriesChart keys={["fed_total_assets", "fed_treasury_holdings", "fed_mbs_holdings"]} defaultRange="20y" allowTransforms={false} height={250}
          labels={{ fed_total_assets: "Total assets", fed_treasury_holdings: "Treasury securities", fed_mbs_holdings: "Mortgage-backed securities" }} />
      </Panel>
    </div>
  );
}
