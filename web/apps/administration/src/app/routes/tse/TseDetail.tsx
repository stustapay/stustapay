import { Edit as EditIcon } from "@mui/icons-material";
import { Stack } from "@mui/material";
import { Loading } from "@stustapay/components";
import { eq, useLiveQuery } from "@tanstack/react-db";
import * as React from "react";
import { useTranslation } from "react-i18next";
import { Navigate, useNavigate, useParams } from "react-router-dom";

import { TseRoutes } from "@/app/routes";
import { DetailField, DetailLayout, DetailView } from "@/components";
import { getTseCollection } from "@/db/collections";
import { useCurrentNode } from "@/hooks";

import { TseExportCard } from "./TseExportCard";

export const TseDetail: React.FC = () => {
  const { t } = useTranslation();
  const { currentNode } = useCurrentNode();
  const { tseId } = useParams();
  const navigate = useNavigate();
  const {
    data: tse,
    isLoading,
    isError,
  } = useLiveQuery(
    (q) =>
      q
        .from({ tses: getTseCollection(currentNode.id) })
        .where(({ tses }) => eq(tses.id, Number(tseId)))
        .findOne(),
    [currentNode.id, tseId]
  );

  if (isError) {
    return <Navigate to={TseRoutes.list()} />;
  }

  if (isLoading || !tse) {
    return <Loading />;
  }

  return (
    <DetailLayout
      title={tse.name}
      routes={TseRoutes}
      actions={[
        {
          label: t("edit"),
          onClick: () => navigate(TseRoutes.edit(tseId)),
          color: "primary",
          icon: <EditIcon />,
        },
      ]}
    >
      <Stack direction="row" spacing={2}>
        <DetailView>
          <DetailField label={t("tse.name")} value={tse.name} />
          <DetailField label={t("tse.type")} value={tse.type} />
          <DetailField label={t("tse.status")} value={tse.status} />
          <DetailField label={t("tse.serial")} value={tse.serial} />
          <DetailField label={t("tse.wsUrl")} value={tse.ws_url} />
          <DetailField label={t("tse.wsTimeout")} value={tse.ws_timeout} />
          <DetailField label={t("tse.hashalgo")} value={tse.hashalgo} />
          <DetailField label={t("tse.timeFormat")} value={tse.time_format} />
          <DetailField label={t("tse.publicKey")} value={tse.public_key} />
          <DetailField label={t("tse.certificate")} value={tse.certificate} />
          <DetailField label={t("tse.processDataEncoding")} value={tse.process_data_encoding} />
          <DetailField label={t("tse.certificateDate")} value={tse.certificate_date} />
          <DetailField label={t("common.description")} value={tse.tse_description} />
          <DetailField label={t("tse.firstOperation")} value={tse.first_operation} />
        </DetailView>
        <TseExportCard key={tse.id} tseId={tse.id} disabled={tse.status === "disabled"} />
      </Stack>
    </DetailLayout>
  );
};
