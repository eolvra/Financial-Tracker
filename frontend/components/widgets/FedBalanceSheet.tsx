"use client";
import { Panel } from "../Common";
import TimeSeriesChart from "../TimeSeriesChart";

export default function FedBalanceSheet() {
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Panel title="Policy rate">
        <TimeSeriesChart keys={["fed_funds_effective", "fed_target_upper", "fed_target_lower"]} defaultRange="20y" allowTransforms={false} height={250}
          howTo={<>The Fed sets a target <b>range</b> for its policy rate (the upper and lower lines); the effective rate is what banks actually charge each other overnight and stays inside that range. Steps up = the Fed tightening; steps down = easing.</>}
          labels={{ fed_funds_effective: "Effective fed funds", fed_target_upper: "Target upper", fed_target_lower: "Target lower" }} />
      </Panel>
      <Panel title="Federal Reserve balance sheet" note="Rising total assets = quantitative easing; falling = quantitative tightening. All three series are in millions of U.S. dollars (H.4.1, Wednesday levels).">
        <TimeSeriesChart keys={["fed_total_assets", "fed_treasury_holdings", "fed_mbs_holdings"]} defaultRange="20y" allowTransforms={false} height={250}
          howTo={<>Everything the Federal Reserve owns, in millions of dollars (1,000,000 on the axis = $1 trillion). Treasury and mortgage-backed securities are its two biggest holdings. A rising total means the Fed is adding money to the financial system (quantitative easing); a falling one means it is withdrawing it.</>}
          labels={{ fed_total_assets: "Total assets", fed_treasury_holdings: "Treasury securities", fed_mbs_holdings: "Mortgage-backed securities" }} />
      </Panel>
    </div>
  );
}
