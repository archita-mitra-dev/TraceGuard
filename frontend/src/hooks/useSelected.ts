import { useSearchParams } from "react-router-dom";

export const useSelected = () => {
  const [params, setParams] = useSearchParams();
  return [params.get("id"), (row: { id: string }) => setParams({ id: row.id })] as const;
};
