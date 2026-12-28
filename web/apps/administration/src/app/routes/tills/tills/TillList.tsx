import { Delete as DeleteIcon, Edit as EditIcon } from "@mui/icons-material";
import { Link, Tooltip } from "@mui/material";
import { DataGrid, GridActionsCellItem, GridColDef } from "@stustapay/framework";
import { useOpenModal } from "@stustapay/modal-provider";
import { ArrayElement } from "@stustapay/utils";
import { eq, useLiveQuery } from "@tanstack/react-db";
import * as React from "react";
import { useTranslation } from "react-i18next";
import { Link as RouterLink, useNavigate } from "react-router-dom";

import { CashRegistersRoutes, TerminalRoutes, TillProfileRoutes, TillRoutes, TseRoutes } from "@/app/routes";
import { ListLayout } from "@/components";
import { UserCell, userValueGetter } from "@/components/table/UserCell";
import { getTillCollection, getTillProfileCollection, getTseCollection, refetchNodeCollection } from "@/db/collections";
import {
  useAutoRefresh,
  useCurrentNode,
  useCurrentUserHasPrivilege,
  useCurrentUserHasPrivilegeAtNode,
  useRenderNode,
} from "@/hooks";

import { getActiveUser } from "./activeUser";

const REFRESH_INTERVAL_MS = 5000;

export const TillList: React.FC = () => {
  const { t } = useTranslation();
  const { currentNode } = useCurrentNode();
  const canManageTills = useCurrentUserHasPrivilege(TillRoutes.privilege);
  const canManageTillsAtNode = useCurrentUserHasPrivilegeAtNode(TillRoutes.privilege);
  const navigate = useNavigate();
  const openModal = useOpenModal();

  const refreshTills = React.useCallback(() => {
    refetchNodeCollection(currentNode.id, "tills", { cancelRefetch: false });
  }, [currentNode.id]);
  useAutoRefresh(refreshTills, REFRESH_INTERVAL_MS);

  const { data: tills, isLoading: isTillsLoading } = useLiveQuery(
    (q) =>
      q
        .from({ tills: getTillCollection(currentNode.id) })
        .join(
          { profiles: getTillProfileCollection(currentNode.id) },
          ({ profiles, tills }) => eq(tills.active_profile_id, profiles.id),
          "left" as const
        )
        .join(
          { tses: getTseCollection(currentNode.id) },
          ({ tills, tses }) => eq(tills.tse_id, tses.id),
          "left" as const
        )
        .select(({ tills, profiles, tses }) => ({
          ...tills,
          profile: profiles,
          tse: tses,
        })),
    [currentNode.id]
  );
  const { dataGridNodeColumn } = useRenderNode();

  const openConfirmDeleteDialog = (tillId: number) => {
    openModal({
      type: "confirm",
      title: t("till.delete"),
      content: t("till.deleteDescription"),
      onConfirm: () => {
        getTillCollection(currentNode.id).delete(tillId);
      },
    });
  };

  const columns: GridColDef<ArrayElement<NonNullable<typeof tills>>>[] = [
    {
      field: "name",
      headerName: t("till.name"),
      flex: 1,
      minWidth: 120,
      renderCell: (params) => (
        <Tooltip title={params.row.description}>
          <Link component={RouterLink} to={TillRoutes.detail(params.row.id, params.row.node_id)}>
            {params.row.name}
          </Link>
        </Tooltip>
      ),
    },
    {
      field: "active_user_id",
      headerName: t("till.activeUser"),
      flex: 1,
      minWidth: 150,
      valueGetter: (_, row) => userValueGetter(getActiveUser(row)),
      renderCell: ({ row }) => <UserCell user={getActiveUser(row)} />,
    },
    {
      field: "current_cash_register_name",
      headerName: t("till.cashRegister"),
      flex: 0.5,
      minWidth: 120,
      renderCell: ({ row }) =>
        row.active_cash_register_id != null ? (
          <Link component={RouterLink} to={CashRegistersRoutes.detail(row.active_cash_register_id, row.node_id)}>
            {row.current_cash_register_name}
          </Link>
        ) : null,
    },
    {
      field: "current_cash_register_balance",
      headerName: t("register.currentBalance"),
      type: "currency",
      width: 120,
    },
    {
      field: "terminal_name",
      headerName: t("till.terminal"),
      flex: 1,
      minWidth: 150,
      renderCell: ({ row }) =>
        row.terminal_id != null ? (
          <Link component={RouterLink} to={TerminalRoutes.detail(row.terminal_id, row.terminal_node_id)}>
            {row.terminal_name}
          </Link>
        ) : null,
    },
    {
      field: "terminal_last_seen",
      headerName: t("terminal.lastSeen"),
      type: "dateTime",
      valueGetter: (value: string | null | undefined) => (value ? new Date(value) : null),
      minWidth: 180,
    },
    {
      field: "profile",
      headerName: t("till.profile"),
      flex: 0.5,
      minWidth: 120,
      valueGetter: (_, row) => row.profile?.name ?? "",
      renderCell: (params) =>
        params.row.profile ? (
          <Link component={RouterLink} to={TillProfileRoutes.detail(params.row.profile.id, params.row.profile.node_id)}>
            {params.row.profile.name}
          </Link>
        ) : null,
    },
    {
      field: "tse_id",
      headerName: t("till.tseId"),
      minWidth: 120,
      valueGetter: (_, row) => row.tse?.name ?? "",
      renderCell: (params) =>
        params.row.tse ? (
          <Link component={RouterLink} to={TseRoutes.detail(params.row.tse.id)}>
            {params.row.tse.name}
          </Link>
        ) : null,
    },
    dataGridNodeColumn,
  ];

  if (canManageTills) {
    columns.push({
      field: "actions",
      type: "actions",
      headerName: t("actions"),
      width: 150,
      getActions: (params) =>
        canManageTillsAtNode(params.row.node_id)
          ? [
              <GridActionsCellItem
                icon={<EditIcon />}
                color="primary"
                label={t("edit")}
                onClick={() => navigate(TillRoutes.edit(params.row.id, params.row.node_id))}
              />,
              <GridActionsCellItem
                icon={<DeleteIcon color="error" />}
                label={t("delete")}
                onClick={() => openConfirmDeleteDialog(params.row.id)}
              />,
            ]
          : [],
    });
  }

  return (
    <ListLayout title={t("till.tills")} routes={TillRoutes}>
      <DataGrid
        autoHeight
        loading={isTillsLoading}
        rows={tills ?? []}
        columns={columns}
        disableRowSelectionOnClick
        disableColumnFilter={false}
        disableColumnSelector={false}
        sx={{ boxShadow: (theme) => theme.shadows[1] }}
      />
    </ListLayout>
  );
};
