import { Till } from "@/db/api/generated";

/** The user who is logged in at the terminal of a till. */
export const getActiveUser = (till: Till) => {
  if (till.active_user_id == null || till.active_user_login == null) {
    return null;
  }

  return {
    id: till.active_user_id,
    login: till.active_user_login,
    display_name: till.active_user_display_name ?? "",
    node_id: till.active_user_node_id ?? till.node_id,
  };
};
