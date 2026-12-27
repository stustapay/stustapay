import {
  ChevronLeft as ChevronLeftIcon,
  ChevronRight as ChevronRightIcon,
  Menu as MenuIcon,
} from "@mui/icons-material";
import {
  Alert,
  AlertTitle,
  Box,
  Breadcrumbs,
  Button,
  Stack,
  CircularProgress,
  CssBaseline,
  Divider,
  Drawer,
  IconButton,
  Link,
  Toolbar,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import useMediaQuery from "@mui/material/useMediaQuery";
import { Loading, TestModeDisclaimer } from "@stustapay/components";
import * as React from "react";
import { useTranslation } from "react-i18next";
import { Navigate, Outlet, Link as RouterLink, useLocation, useNavigate } from "react-router-dom";

import { findNode, useGetTreeForCurrentUserQuery, useLogoutMutation, useTreeForCurrentUser } from "@/api";
import { config } from "@/api/common";
import { AppBar, DrawerHeader, Main } from "@/components";
import { drawerWidth } from "@/components/layouts/constants";
import { useCurrentNode } from "@/hooks";
import { selectCurrentUser, useAppSelector } from "@/store";

import { NavigationTree } from "./navigation-tree";

const BreadcrumbHeader: React.FC = () => {
  const { t } = useTranslation();
  const tree = useTreeForCurrentUser();
  const { currentNode } = useCurrentNode();

  const nodes = React.useMemo(() => {
    const idxOfUserRoot = currentNode.parent_ids.indexOf(tree.id);
    if (currentNode.parent == currentNode.id || idxOfUserRoot < 0) {
      return [currentNode];
    }
    const idsToUserRoot = currentNode.parent_ids.slice(idxOfUserRoot);
    return [...idsToUserRoot.map((nodeId) => findNode(nodeId, tree)), currentNode];
  }, [currentNode, tree]);

  React.useEffect(() => {
    let filteredNodes = [...nodes];
    if (currentNode.event_node_id != null) {
      const indexOfEventNode = filteredNodes.findIndex((node) => node?.id === currentNode.event_node_id);
      if (indexOfEventNode >= 0) {
        filteredNodes = filteredNodes.slice(indexOfEventNode);
      }
    }
    const breadcrumbPath = filteredNodes
      .map((node) => node?.name)
      .filter(Boolean)
      .join(" / ");
    document.title = breadcrumbPath ? `SSP - ${breadcrumbPath}` : t("StuStaPay");
  }, [nodes, t, currentNode.event_node_id]);

  return (
    <Stack sx={{ flexGrow: 1, alignItems: "center" }} direction="row" spacing={3}>
      <Typography variant="h6" component="div">
        <RouterLink to="/" style={{ textDecoration: "none", color: "inherit" }}>
          {t("StuStaPay")}
        </RouterLink>
      </Typography>
      <Typography variant="h6" component="div">
        <Breadcrumbs sx={{ color: "inherit" }}>
          {nodes.map((node) => (
            <Link key={node?.id} component={RouterLink} to={`/node/${node?.id}`} sx={{ color: "inherit" }}>
              {node?.name}
            </Link>
          ))}
        </Breadcrumbs>
      </Typography>
    </Stack>
  );
};

export const AuthenticatedRoot: React.FC = () => {
  const { t } = useTranslation();
  const theme = useTheme();
  const isDesktop = useMediaQuery(theme.breakpoints.up("md"), { noSsr: true });
  const [open, setOpen] = React.useState(isDesktop);
  const location = useLocation();
  const [logout] = useLogoutMutation();
  const navigate = useNavigate();

  const user = useAppSelector(selectCurrentUser);

  const { isLoading: isTreeLoading, error: treeError } = useGetTreeForCurrentUserQuery();

  React.useEffect(() => {
    setOpen(isDesktop);
  }, [isDesktop]);

  React.useEffect(() => {
    if (!isDesktop) {
      setOpen(false);
    }
  }, [location.pathname, isDesktop]);

  if (!user) {
    const next = location.pathname !== "/logout" ? `?next=${location.pathname}` : "";
    return <Navigate to={`/login${next}`} />;
  }

  const handleDrawerOpen = () => {
    setOpen(true);
  };

  const handleDrawerClose = () => {
    setOpen(false);
  };

  const handleLogout = () => {
    logout()
      .unwrap()
      .then(() => {
        navigate("/login");
      })
      .catch((err) => console.error("error during logout", err));
  };

  return (
    <Box sx={{ display: "flex" }}>
      <CssBaseline />
      <AppBar position="fixed" open={open} isDesktop={isDesktop}>
        <Toolbar>
          <IconButton
            color="inherit"
            aria-label="open drawer"
            onClick={handleDrawerOpen}
            edge="start"
            sx={{ mr: 2, ...(isDesktop && open && { display: "none" }) }}
          >
            <MenuIcon />
          </IconButton>
          {!isTreeLoading && !treeError && isDesktop && <BreadcrumbHeader />}
          <Button component={RouterLink} color="inherit" to="/profile">
            {t("auth.profile")}
          </Button>
          <Button color="inherit" onClick={handleLogout}>
            {t("logout")}
          </Button>
        </Toolbar>
      </AppBar>
      <Drawer
        sx={{
          width: drawerWidth,
          flexShrink: 0,
          "& .MuiDrawer-paper": {
            width: drawerWidth,
            boxSizing: "border-box",
          },
        }}
        variant={isDesktop ? "persistent" : "temporary"}
        anchor="left"
        open={open}
        onClose={handleDrawerClose}
        ModalProps={{ keepMounted: true }}
      >
        <DrawerHeader>
          <IconButton onClick={handleDrawerClose}>
            {theme.direction === "ltr" ? <ChevronLeftIcon /> : <ChevronRightIcon />}
          </IconButton>
        </DrawerHeader>
        <Divider />
        {/* <Sidebar /> */}
        {isTreeLoading ? (
          <Loading />
        ) : treeError ? (
          <Alert severity="error">
            <AlertTitle>Error loading tree data</AlertTitle>
          </Alert>
        ) : (
          <NavigationTree />
        )}
      </Drawer>
      <Main open={open} isDesktop={isDesktop}>
        <DrawerHeader />
        <TestModeDisclaimer testMode={config.testMode} testModeMessage={config.testModeMessage} />
        <React.Suspense fallback={<CircularProgress />}>
          {isTreeLoading ? (
            <Loading />
          ) : treeError ? (
            <Alert severity="error">
              <AlertTitle>Error loading tree data</AlertTitle>
            </Alert>
          ) : (
            <Outlet />
          )}
        </React.Suspense>
      </Main>
    </Box>
  );
};
