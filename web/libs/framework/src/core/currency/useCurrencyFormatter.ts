import * as React from "react";

import { createCurrencyFormatter, CurrencyFormatter } from "./createCurrencyFormatter";
import { useCurrencyIdentifier } from "./CurrencyProvider";

export const useCurrencyFormatter = (): CurrencyFormatter => {
  const currency = useCurrencyIdentifier();

  return React.useMemo(() => createCurrencyFormatter(currency), [currency]);
};
