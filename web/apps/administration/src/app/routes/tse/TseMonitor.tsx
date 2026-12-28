import { Alert, Checkbox, Chip, FormControlLabel, Link, MenuItem, Paper, TextField, Typography } from "@mui/material";
import { DataGrid, GridColDef } from "@stustapay/framework";
import { StringyBoolean, useQueryState } from "@stustapay/utils";
import { DateTime } from "luxon";
import * as React from "react";
import { useTranslation } from "react-i18next";
import { Link as RouterLink } from "react-router-dom";
import { z } from "zod";

import { TseHealth, TseSignatureEntry, TseSignatureStatus, TseStatus, useGetTseMonitorQuery } from "@/api";
import { OrderRoutes, TillRoutes, TseRoutes } from "@/app/routes";
import { ListLayout } from "@/components";
import { useCurrentNode } from "@/hooks";

const POLLING_INTERVAL_MS = 5000;
/** the signature processor gives up on a signature after this time */
const SIGNATURE_TIMEOUT_SECONDS = 10;
/** the api only returns this many of the latest signatures */
const SIGNATURE_LIMIT = 100;

const FilterOptionsSchema = z.object({
  tseId: z.coerce.number().default(0),
  failuresOnly: StringyBoolean.default(false),
});

const tseStatusColor = {
  new: "info",
  active: "success",
  disabled: "default",
  failed: "error",
} as const satisfies Record<TseStatus, string>;

const signatureStatusColor = {
  new: "default",
  pending: "info",
  done: "success",
  failure: "error",
} as const satisfies Record<TseSignatureStatus, string>;

const formatAge = (timestamp: string | null) => (timestamp ? DateTime.fromISO(timestamp).toRelative() : "");

const formatDuration = (seconds: number | null | undefined) => (seconds != null ? `${seconds.toFixed(2)} s` : "");

const isOverdue = (timestamp: string | null) =>
  timestamp != null && DateTime.now().diff(DateTime.fromISO(timestamp), "seconds").seconds > SIGNATURE_TIMEOUT_SECONDS;

export const TseMonitor: React.FC = () => {
  const { t } = useTranslation();
  const { currentNode } = useCurrentNode();
  const [filterOptions, setFilterOptions] = useQueryState<{ tseId: number; failuresOnly: boolean }>(
    { tseId: 0, failuresOnly: false },
    FilterOptionsSchema
  );

  const {
    currentData: monitor,
    isLoading,
    isFetching,
    isError,
  } = useGetTseMonitorQuery(
    {
      nodeId: currentNode.id,
      tseId: filterOptions.tseId || undefined,
      failuresOnly: filterOptions.failuresOnly,
    },
    { pollingInterval: POLLING_INTERVAL_MS, skipPollingIfUnfocused: true, refetchOnMountOrArgChange: true }
  );
  const loading = isLoading || (isFetching && !monitor);

  const tseColumns: GridColDef<TseHealth>[] = [
    {
      field: "tse_name",
      headerName: t("tse.name"),
      flex: 1,
      renderCell: ({ row }) => (
        <Link component={RouterLink} to={TseRoutes.detail(row.tse_id)}>
          {row.tse_name}
        </Link>
      ),
    },
    {
      field: "status",
      headerName: t("tse.status"),
      width: 120,
      renderCell: ({ row }) => <Chip size="small" label={row.status} color={tseStatusColor[row.status]} />,
    },
    { field: "unsigned_count", headerName: t("tse.monitor.unsigned"), type: "number", width: 120 },
    {
      field: "oldest_unsigned_at",
      headerName: t("tse.monitor.oldestUnsigned"),
      width: 180,
      renderCell: ({ row }) => (
        <Typography variant="inherit" color={isOverdue(row.oldest_unsigned_at) ? "error" : "inherit"}>
          {formatAge(row.oldest_unsigned_at)}
        </Typography>
      ),
    },
    {
      field: "failures_last_hour",
      headerName: t("tse.monitor.failuresLastHour"),
      type: "number",
      width: 180,
      renderCell: ({ row }) => (
        <Typography variant="inherit" color={row.failures_last_hour > 0 ? "error" : "inherit"}>
          {row.failures_last_hour}
        </Typography>
      ),
    },
    {
      field: "avg_duration_last_hour",
      headerName: t("tse.monitor.avgDurationLastHour"),
      type: "number",
      width: 220,
      valueFormatter: formatDuration,
    },
    {
      field: "last_success_at",
      headerName: t("tse.monitor.lastSuccess"),
      width: 180,
      valueFormatter: formatAge,
    },
  ];

  const signatureColumns: GridColDef<TseSignatureEntry>[] = [
    {
      field: "created",
      headerName: t("tse.monitor.time"),
      type: "dateTime",
      valueGetter: (value: string) => new Date(value),
      width: 200,
    },
    {
      field: "tse_id",
      headerName: t("tse.monitor.tseId"),
      type: "number",
      width: 90,
      valueFormatter: (value: number | null) => (value != null ? String(value) : ""),
    },
    {
      field: "tse_name",
      headerName: t("tse.tse"),
      width: 120,
      renderCell: ({ row }) =>
        row.tse_id != null ? (
          <Link component={RouterLink} to={TseRoutes.detail(row.tse_id)}>
            {row.tse_name}
          </Link>
        ) : null,
    },
    { field: "till_id", headerName: t("tse.monitor.tillId"), type: "number", width: 90, valueFormatter: String },
    {
      field: "till_name",
      headerName: t("common.till"),
      flex: 1,
      minWidth: 150,
      renderCell: ({ row }) =>
        row.till_is_virtual ? (
          row.till_name
        ) : (
          <Link component={RouterLink} to={TillRoutes.detail(row.till_id, row.till_node_id)}>
            {row.till_name}
          </Link>
        ),
    },
    { field: "tse_transaction", headerName: t("tse.monitor.tseTransaction"), width: 140 },
    {
      field: "order_id",
      headerName: t("tse.monitor.orderId"),
      type: "number",
      valueFormatter: String,
      width: 100,
      renderCell: ({ row }) => (
        <Link component={RouterLink} to={OrderRoutes.detail(row.order_id, row.till_node_id)}>
          {row.order_id}
        </Link>
      ),
    },
    {
      field: "status",
      headerName: t("tse.status"),
      width: 110,
      renderCell: ({ row }) => <Chip size="small" label={row.status} color={signatureStatusColor[row.status]} />,
    },
    {
      field: "duration",
      headerName: t("tse.monitor.duration"),
      type: "number",
      width: 100,
      valueFormatter: formatDuration,
    },
    { field: "error_message", headerName: t("tse.monitor.error"), flex: 2, minWidth: 200 },
  ];

  return (
    <ListLayout title={t("tse.monitor.title")}>
      {isError && <Alert severity="error">{t("tse.monitor.loadFailed")}</Alert>}
      {monitor != null && monitor.unassigned_count > 0 && (
        <Alert severity="warning">
          {t("tse.monitor.unassigned", {
            count: monitor.unassigned_count,
            age: formatAge(monitor.oldest_unassigned_at),
          })}
        </Alert>
      )}
      <DataGrid
        autoHeight
        hideFooter
        showToolbar={false}
        loading={loading}
        rows={monitor?.tses ?? []}
        getRowId={(row) => row.tse_id}
        columns={tseColumns}
        disableRowSelectionOnClick
        sx={{ boxShadow: (theme) => theme.shadows[1] }}
      />
      {currentNode.event_node_id !== currentNode.id && (
        <Typography variant="body2" color="textSecondary" sx={{ mt: 1 }}>
          {t("tse.monitor.countsCoverAllTills")}
        </Typography>
      )}
      <Paper sx={{ p: 1, mt: 2, display: "flex", alignItems: "center", gap: 2 }}>
        <TextField
          select
          size="small"
          label={t("tse.tse")}
          value={filterOptions.tseId}
          onChange={(evt) => setFilterOptions({ ...filterOptions, tseId: Number(evt.target.value) })}
          sx={{ minWidth: 200 }}
        >
          <MenuItem value={0}>{t("tse.monitor.allTses")}</MenuItem>
          {(monitor?.tses ?? []).map((tse) => (
            <MenuItem key={tse.tse_id} value={tse.tse_id}>
              {tse.tse_name}
            </MenuItem>
          ))}
        </TextField>
        <FormControlLabel
          control={
            <Checkbox
              checked={filterOptions.failuresOnly}
              onChange={(evt) => setFilterOptions({ ...filterOptions, failuresOnly: evt.target.checked })}
            />
          }
          label={t("tse.monitor.failuresOnly")}
        />
        {monitor != null && monitor.signatures.length >= SIGNATURE_LIMIT && (
          <Typography variant="body2" color="textSecondary">
            {t("tse.monitor.limited", { limit: SIGNATURE_LIMIT })}
          </Typography>
        )}
      </Paper>
      <DataGrid
        autoHeight
        loading={loading}
        rows={monitor?.signatures ?? []}
        getRowId={(row) => row.order_id}
        columns={signatureColumns}
        disableRowSelectionOnClick
        sx={{ boxShadow: (theme) => theme.shadows[1] }}
      />
    </ListLayout>
  );
};
