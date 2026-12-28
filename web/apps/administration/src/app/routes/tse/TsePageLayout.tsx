import { MonitorHeart as MonitorHeartIcon, Shield as ShieldIcon } from "@mui/icons-material";
import { Box } from "@mui/material";
import * as React from "react";
import { useTranslation } from "react-i18next";
import { Outlet, useLocation } from "react-router-dom";

import { TseRoutes } from "@/app/routes";
import { ResponsivePageTabs } from "@/components";

export const TsePageLayout: React.FC = () => {
  const { t } = useTranslation();
  const { pathname } = useLocation();

  const tabs = [
    {
      value: TseRoutes.list(),
      label: t("tse.monitor.tab"),
      to: TseRoutes.list(),
      icon: <MonitorHeartIcon />,
    },
    {
      value: TseRoutes.action("list"),
      label: t("tse.tses"),
      to: TseRoutes.action("list"),
      icon: <ShieldIcon />,
    },
  ];
  // the monitor lives at the base path, every other page belongs to the TSE list
  const isMonitor = pathname.replace(/\/$/, "") === TseRoutes.list();

  return (
    <Box>
      <ResponsivePageTabs
        value={isMonitor ? TseRoutes.list() : TseRoutes.action("list")}
        tabs={tabs}
        ariaLabel="TSEs"
      />
      <Box sx={{ mt: 2 }}>
        <Outlet />
      </Box>
    </Box>
  );
};
