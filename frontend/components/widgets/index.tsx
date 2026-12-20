"use client";
import type { Card } from "@/lib/types";
import YieldCurve from "./YieldCurve";
import FedBalanceSheet from "./FedBalanceSheet";
import FxCompare from "./FxCompare";
import CategoryInflation from "./CategoryInflation";
import PurchasingPower from "./PurchasingPower";
import RecessionPanel from "./RecessionPanel";
import DecisionTools from "./DecisionTools";
import WorldCompare from "./WorldCompare";

export const WIDGETS: Record<string, React.ComponentType<{ cards: Card[] }>> = {
  yield_curve: YieldCurve,
  fed_balance_sheet: FedBalanceSheet,
  fx_compare: FxCompare,
  category_inflation: CategoryInflation,
  purchasing_power_calculator: PurchasingPower,
  recession_panel: RecessionPanel,
  decision_tools: DecisionTools,
  world_compare: WorldCompare,
};
