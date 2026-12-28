import * as React from "react";
import { createBrowserRouter, Navigate, RouterProvider } from "react-router-dom";

import { ErrorPage } from "./ErrorPage";
import { AuthenticatedRoot, PrivilegeGuard, UnauthenticatedRoot } from "./layout";
import { NodeProvider } from "./provider";
import { AccountDetail, SystemAccountList } from "./routes/accounts";
import { Login, Profile } from "./routes/auth";
import { CashierCloseOut, CashierShiftDetail } from "./routes/cashiers";
import {
  CustomerDetail,
  CustomerTagSwap,
  CustomersWithBlockedPayout,
  CustomerPageLayout,
  CustomerSearch,
} from "./routes/customers";
import { EventCreate, NodeOverview, NodePageLayout, NodeSettings, NodeCreate, RevenueReports } from "./routes/nodes";
import { AuditLogList, AuditLogDetail } from "./routes/nodes/audit-logs";
import { DsfinvkExport } from "./routes/nodes/DsfinvkExport";
import { NodeStats } from "./routes/nodes/stats";
import { SumupOauthCallback } from "./routes/nodes/SumupOauthCallback";
import { OrderBon, OrderDetail, SaleEdit, TransactionDetail } from "./routes/orders";
import { PayoutRunCreate, PayoutRunDetail, PayoutRunList } from "./routes/payouts";
import { ProductCreate, ProductDetail, ProductList, ProductUpdate } from "./routes/products";
import { SumUpCheckoutList, SumUpPageLayout, SumUpTransactionList, SumUpTransactionDetail } from "./routes/sumup";
import { TaxRateCreate, TaxRateList, TaxRateUpdate } from "./routes/tax-rates";
import {
  MdmDeviceList,
  TerminalCreate,
  TerminalDetail,
  TerminalList,
  TerminalOverview,
  TerminalPageLayout,
  TerminalUpdate,
} from "./routes/terminals";
import {
  ExternalTicketList,
  TicketCreate,
  TicketDetail,
  TicketList,
  TicketPageLayout,
  TicketUpdate,
} from "./routes/tickets";
import {
  TillButtonCreate,
  TillButtonList,
  TillButtonUpdate,
  TillCreate,
  TillDetail,
  TillLayoutCreate,
  TillLayoutDetail,
  TillLayoutList,
  TillLayoutUpdate,
  TillList,
  TillPageLayout,
  TillProfileCreate,
  TillProfileDetail,
  TillProfileList,
  TillProfileUpdate,
  CashRegisterCreate,
  CashRegisterList,
  CashRegisterStockingCreate,
  CashRegisterStockingDetail,
  CashRegisterStockingList,
  CashRegisterStockingUpdate,
  CashRegisterTransfer,
  CashRegisterUpdate,
  CashRegisterDetail,
  TillUpdate,
} from "./routes/tills";
import { TseCreate, TseDetail, TseList, TseMonitor, TsePageLayout, TseUpdate } from "./routes/tse";
import {
  FindUserTags,
  UserTagDetail,
  UserTagPageLayout,
  UserTagsCreate,
  UserTagSecretCreate,
  UserTagVariantCreate,
  UserTagVariantList,
  UserTagVariantUpdate,
} from "./routes/user-tags";
import {
  UserCreate,
  UserDetail,
  UserList,
  UserPasswordChange,
  UserRoleCreate,
  UserRoleList,
  UserRoleUpdate,
  UserUpdate,
  UserToRoleList,
  UserRoleDetail,
  UserToRoleUpdate,
} from "./routes/users";

const router = createBrowserRouter([
  {
    path: "/",
    element: <AuthenticatedRoot />,
    errorElement: <ErrorPage />,
    children: [
      {
        path: "profile",
        element: <Profile />,
      },
      {
        path: "node/:nodeId",
        element: <NodeProvider />,
        children: [
          {
            path: "",
            element: <NodePageLayout />,
            children: [
              { index: true, element: <NodeOverview /> },
              { path: "stats", element: <NodeStats /> },
              {
                path: "settings/sumup-redirect",
                element: <SumupOauthCallback />,
              },
              {
                path: "settings",
                element: <NodeSettings />,
              },
              {
                path: "audit-logs/:auditLogId",
                element: <AuditLogDetail />,
              },
              {
                path: "audit-logs",
                element: <AuditLogList />,
              },
              {
                path: "reports",
                element: <RevenueReports />,
              },
              {
                path: "system-accounts",
                element: <SystemAccountList />,
              },
              {
                path: "system-accounts/:accountId",
                element: <AccountDetail />,
              },
              {
                path: "payout-runs",
                element: <PayoutRunList />,
              },
              {
                path: "payout-runs/new",
                element: <PayoutRunCreate />,
              },
              {
                path: "payout-runs/:payoutRunId",
                element: <PayoutRunDetail />,
              },
              {
                path: "tax-rates",
                element: <TaxRateList />,
              },
              {
                path: "tax-rates/new",
                element: <TaxRateCreate />,
              },
              {
                path: "tax-rates/:taxRateId/edit",
                element: <TaxRateUpdate />,
              },
              {
                path: "dsfinvk",
                element: <DsfinvkExport />,
              },
            ],
          },
          {
            path: "create-event",
            element: <EventCreate />,
          },
          {
            path: "create-node",
            element: <NodeCreate />,
          },
          {
            path: "products",
            children: [
              {
                index: true,
                element: <ProductList />,
              },
              {
                path: "new",
                element: <ProductCreate />,
              },
              {
                path: ":productId/edit",
                element: <ProductUpdate />,
              },
              {
                path: ":productId",
                element: <ProductDetail />,
              },
            ],
          },
          {
            path: "customers",
            element: <CustomerPageLayout />,
            children: [
              {
                index: true,
                element: <CustomerSearch />,
              },
              {
                path: "blocked-payout",
                element: <CustomersWithBlockedPayout />,
              },
              {
                path: "swap-tag",
                element: <CustomerTagSwap />,
              },
              {
                path: ":customerId",
                element: <CustomerDetail />,
              },
            ],
          },
          {
            path: "sumup",
            element: <SumUpPageLayout />,
            children: [
              {
                index: true,
                element: <SumUpTransactionList />,
              },
              {
                path: "checkouts",
                element: <SumUpCheckoutList />,
              },
              {
                path: ":transactionId",
                element: <SumUpTransactionDetail />,
              },
            ],
          },
          {
            path: "tickets",
            element: <TicketPageLayout />,
            children: [
              {
                path: "external-tickets",
                element: <ExternalTicketList />,
              },
              {
                index: true,
                element: <TicketList />,
              },
              {
                path: "new",
                element: <TicketCreate />,
              },
              {
                path: ":ticketId/edit",
                element: <TicketUpdate />,
              },
              {
                path: ":ticketId",
                element: <TicketDetail />,
              },
            ],
          },
          {
            path: "tills",
            element: <TillPageLayout />,
            children: [
              {
                index: true,
                element: <TillList />,
              },
              {
                // former location of the till list, would otherwise be taken for a till id
                path: "list",
                element: <Navigate to=".." replace />,
              },
              {
                path: "profiles",
                element: <TillProfileList />,
              },
              {
                path: "profiles/new",
                element: <TillProfileCreate />,
              },
              {
                path: "profiles/:profileId/edit",
                element: <TillProfileUpdate />,
              },
              {
                path: "profiles/:profileId",
                element: <TillProfileDetail />,
              },
              {
                path: "layouts",
                element: <TillLayoutList />,
              },
              {
                path: "layouts/new",
                element: <TillLayoutCreate />,
              },
              {
                path: "layouts/:layoutId/edit",
                element: <TillLayoutUpdate />,
              },
              {
                path: "layouts/:layoutId",
                element: <TillLayoutDetail />,
              },
              {
                path: "buttons",
                element: <TillButtonList />,
              },
              {
                path: "buttons/new",
                element: <TillButtonCreate />,
              },
              {
                path: "buttons/:buttonId/edit",
                element: <TillButtonUpdate />,
              },
              {
                path: "registers",
                element: <CashRegisterList />,
              },
              {
                path: "registers/new",
                element: <CashRegisterCreate />,
              },
              {
                path: "registers/:registerId",
                element: <CashRegisterDetail />,
              },
              {
                path: "registers/:registerId/edit",
                element: <CashRegisterUpdate />,
              },
              {
                path: "registers/:registerId/transfer",
                element: <CashRegisterTransfer />,
              },
              {
                path: "stockings",
                element: <CashRegisterStockingList />,
              },
              {
                path: "stockings/new",
                element: <CashRegisterStockingCreate />,
              },
              {
                path: "stockings/:stockingId",
                element: <CashRegisterStockingDetail />,
              },
              {
                path: "stockings/:stockingId/edit",
                element: <CashRegisterStockingUpdate />,
              },
              {
                path: "new",
                element: <TillCreate />,
              },
              {
                path: ":tillId/edit",
                element: <TillUpdate />,
              },
              {
                path: ":tillId",
                element: <TillDetail />,
              },
            ],
          },
          {
            path: "terminals",
            element: <TerminalPageLayout />,
            children: [
              {
                index: true,
                element: <TerminalOverview />,
              },
              {
                path: "list",
                element: <TerminalList />,
              },
              {
                path: "mdm",
                element: <MdmDeviceList />,
              },
              {
                path: "new",
                element: <TerminalCreate />,
              },
              {
                path: ":terminalId/edit",
                element: <TerminalUpdate />,
              },
              {
                path: ":terminalId",
                element: <TerminalDetail />,
              },
            ],
          },
          {
            path: "user-tags",
            element: (
              <PrivilegeGuard privilege="node_administration">
                <UserTagPageLayout />
              </PrivilegeGuard>
            ),
            children: [
              {
                index: true,
                element: <FindUserTags />,
              },
              {
                path: "create-secret",
                element: <UserTagSecretCreate />,
              },
              {
                path: "create-tags",
                element: <UserTagsCreate />,
              },
              {
                path: "variants",
                element: <UserTagVariantList />,
              },
              {
                path: "variants/new",
                element: <UserTagVariantCreate />,
              },
              {
                path: "variants/:userTagVariantId/edit",
                element: <UserTagVariantUpdate />,
              },
              {
                path: ":userTagId",
                element: <UserTagDetail />,
              },
            ],
          },
          {
            path: "orders",
            children: [
              {
                path: ":orderId/edit",
                element: <SaleEdit />,
              },
              {
                path: ":orderId/bon",
                element: <OrderBon />,
              },
              {
                path: ":orderId",
                element: <OrderDetail />,
              },
            ],
          },
          {
            path: "transactions",
            children: [
              {
                path: ":transactionId",
                element: <TransactionDetail />,
              },
            ],
          },
          {
            path: "users",
            children: [
              {
                index: true,
                element: <UserList />,
              },
              {
                path: "new",
                element: <UserCreate />,
              },
              {
                path: "roles",
                children: [
                  {
                    index: true,
                    element: <UserRoleList />,
                  },
                  {
                    path: "new",
                    element: <UserRoleCreate />,
                  },
                  {
                    path: ":roleId",
                    element: <UserRoleDetail />,
                  },
                  {
                    path: ":roleId/edit",
                    element: <UserRoleUpdate />,
                  },
                ],
              },
              {
                path: ":userId/edit",
                element: <UserUpdate />,
              },
              {
                path: ":userId/change-password",
                element: <UserPasswordChange />,
              },
              {
                path: ":userId/close-out",
                element: <CashierCloseOut />,
              },
              {
                path: ":userId/shifts/:shiftId",
                element: <CashierShiftDetail />,
              },
              {
                path: ":userId",
                element: <UserDetail />,
              },
            ],
          },
          {
            path: "user-to-roles",
            children: [
              {
                index: true,
                element: <UserToRoleList />,
              },
              {
                path: "new",
                element: <UserToRoleUpdate />,
              },
              {
                path: ":userId/edit",
                element: <UserToRoleUpdate />,
              },
            ],
          },
          {
            path: "tses",
            element: (
              <PrivilegeGuard privilege="node_administration">
                <TsePageLayout />
              </PrivilegeGuard>
            ),
            children: [
              {
                index: true,
                element: <TseMonitor />,
              },
              {
                path: "list",
                element: <TseList />,
              },
              {
                path: "new",
                element: <TseCreate />,
              },
              {
                path: ":tseId/edit",
                element: <TseUpdate />,
              },
              {
                path: ":tseId",
                element: <TseDetail />,
              },
            ],
          },
        ],
      },
    ],
  },
  {
    element: <UnauthenticatedRoot />,
    errorElement: <ErrorPage />,
    children: [
      {
        path: "/login",
        element: <Login />,
      },
    ],
  },
]);

export const Router: React.FC = () => {
  return <RouterProvider router={router} />;
};
