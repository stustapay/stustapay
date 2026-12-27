import { FileDownload as FileDownloadIcon, Sync as SyncIcon } from "@mui/icons-material";
import { LoadingButton } from "@mui/lab";
import { Alert, Card, CardContent, Stack, Typography } from "@mui/material";
import { formatDate } from "@stustapay/utils";
import * as React from "react";
import { useTranslation } from "react-i18next";
import { toast } from "react-toastify";

import { useCancelTseExportMutation, useGetTseExportStateQuery, useRequestTseExportMutation } from "@/api";
import { downloadBlob } from "@/core/download";
import { downloadTseExport } from "@/db/api/generated";
import { client } from "@/db/api/generated/client.gen";
import { useCurrentNode } from "@/hooks";

const formatSize = (bytes: number) => `${(bytes / 1024 / 1024).toFixed(1)} MiB`;

export const TseExportCard: React.FC<{ tseId: number; disabled: boolean }> = ({ tseId, disabled }) => {
  const { t } = useTranslation();
  const { currentNode } = useCurrentNode();
  const [inProgress, setInProgress] = React.useState(false);
  const [downloading, setDownloading] = React.useState(false);
  const { data: state, error } = useGetTseExportStateQuery(
    { nodeId: currentNode.id, tseId },
    { pollingInterval: inProgress ? 2000 : 0 }
  );
  const [requestExport, { isLoading: requesting }] = useRequestTseExportMutation();

  const [cancelExport, { isLoading: cancelling }] = useCancelTseExportMutation();

  const latestExport = state?.latest_export;
  const status = latestExport?.status;

  React.useEffect(() => {
    setInProgress(status === "pending" || status === "running");
  }, [status]);

  const handleSync = async (isFull: boolean) => {
    try {
      await requestExport({ nodeId: currentNode.id, tseId, isFull }).unwrap();
    } catch {
      toast.error(t("tse.export.syncError"));
    }
  };

  const handleCancel = async () => {
    try {
      await cancelExport({ nodeId: currentNode.id, tseId }).unwrap();
    } catch {
      toast.error(t("tse.export.cancelError"));
    }
  };

  const handleDownload = async () => {
    setDownloading(true);
    try {
      const { data } = await downloadTseExport({
        client,
        path: { tse_id: tseId },
        query: { node_id: currentNode.id },
        parseAs: "blob",
        throwOnError: true,
      });
      downloadBlob(data as Blob, `tse_${tseId}.tar`);
    } catch {
      toast.error(t("tse.export.downloadError"));
    } finally {
      setDownloading(false);
    }
  };

  return (
    <Card>
      <CardContent>
        <Stack spacing={2}>
          <Typography variant="h6">{t("tse.export.title")}</Typography>
          <Typography color="text.secondary">{t("tse.export.description")}</Typography>

          {error && <Alert severity="error">{t("tse.export.loadError")}</Alert>}
          {state && (
            <Typography>
              {state.synced_until
                ? t("tse.export.syncedUntil", {
                    date: formatDate(state.synced_until),
                    size: formatSize(state.stored_bytes),
                  })
                : t("tse.export.neverSynced")}
            </Typography>
          )}
          {status === "pending" && <Alert severity="info">{t("tse.export.pending")}</Alert>}
          {status === "running" && (
            <Alert severity="info">{t("tse.export.running", { size: formatSize(latestExport?.n_bytes ?? 0) })}</Alert>
          )}
          {status === "failed" && (
            <Alert severity="error">{t("tse.export.failed", { error: latestExport?.error_message })}</Alert>
          )}
          {status === "failed" && state?.synced_until && (
            <Typography color="text.secondary">{t("tse.export.fullSyncDescription")}</Typography>
          )}
          {state?.needs_sync && state.synced_until && !inProgress && (
            <Alert severity="warning">{t("tse.export.needsSync")}</Alert>
          )}

          <Stack direction="row" spacing={2}>
            <LoadingButton
              variant="contained"
              onClick={() => handleSync(false)}
              loading={requesting || inProgress}
              loadingPosition="start"
              startIcon={<SyncIcon />}
              disabled={!state || disabled || currentNode.read_only}
            >
              {t("tse.export.sync")}
            </LoadingButton>
            {status === "pending" && (
              <LoadingButton
                variant="outlined"
                onClick={handleCancel}
                loading={cancelling}
                disabled={currentNode.read_only}
              >
                {t("common.cancel")}
              </LoadingButton>
            )}
            {status === "failed" && state?.synced_until && (
              <LoadingButton
                variant="outlined"
                onClick={() => handleSync(true)}
                loading={requesting}
                disabled={disabled || currentNode.read_only}
              >
                {t("tse.export.fullSync")}
              </LoadingButton>
            )}
            <LoadingButton
              variant="outlined"
              onClick={handleDownload}
              loading={downloading}
              loadingPosition="start"
              startIcon={<FileDownloadIcon />}
              disabled={!state?.synced_until}
            >
              {t("tse.export.download")}
            </LoadingButton>
          </Stack>
        </Stack>
      </CardContent>
    </Card>
  );
};
