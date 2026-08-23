import { useAuth } from '../context/AuthContext.jsx';

/**
 * 角色不足時完全不渲染 children，因此其內部的任何 API 呼叫（如資料載入的 useEffect）
 * 也不會被觸發，達到「不發出該區塊的 API 請求」的要求。
 */
export function RoleGate({ roles, children }) {
  const { user } = useAuth();

  if (!user || !roles.includes(user.role)) {
    return null;
  }

  return children;
}
