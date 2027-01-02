import type { Entry } from "@/features/wastage/types";
export type Summary = {
  total: string;
  entries: number;
  manual: number;
  photos: number;
};
export type Dashboard = {
  today: Summary;
  week: Summary;
  month: Summary;
  recent: Entry[];
};
export type ReportRow = {
  label: string;
  total: string;
  entries: number;
  share: number;
};
export type Report = Summary & {
  date_from: string;
  date_to: string;
  manual_share: number;
  by_day: ReportRow[];
  by_item: ReportRow[];
  by_type: ReportRow[];
};
