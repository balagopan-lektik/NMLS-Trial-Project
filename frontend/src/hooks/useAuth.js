import { useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api.js";

export function useCurrentUserQuery() {
  return useQuery({
    queryKey: ["auth", "me"],
    queryFn: () => api.getCurrentUser(),
  });
}

export function useLogoutMutation() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.logout(),
    onSuccess: () => {
      navigate("/login", { replace: true });
      setTimeout(() => {
        queryClient.clear();
      }, 0);
    },
  });
}

export function useProfileData(entityType, loadProfile, id) {
  const navigate = useNavigate();
  const userQuery = useCurrentUserQuery();
  const profileQuery = useQuery({
    queryKey: [entityType, id],
    queryFn: () => loadProfile(id),
    enabled: Boolean(userQuery.data),
  });
  const logoutMutation = useLogoutMutation();

  useEffect(() => {
    if (
      (userQuery.error instanceof ApiError &&
        userQuery.error.status === 401) ||
      (profileQuery.error instanceof ApiError &&
        profileQuery.error.status === 401)
    ) {
      navigate("/login", { replace: true });
    }
  }, [navigate, profileQuery.error, userQuery.error]);

  const activeError =
    userQuery.error ?? profileQuery.error ?? logoutMutation.error;
  const isUnauthorized =
    activeError instanceof ApiError && activeError.status === 401;

  return {
    loading:
      userQuery.isLoading ||
      (Boolean(userQuery.data) && profileQuery.isLoading),
    user: userQuery.data ?? null,
    profile: profileQuery.data ?? null,
    error: isUnauthorized ? "" : (activeError?.message ?? ""),
    logout: () => logoutMutation.mutate(),
  };
}
