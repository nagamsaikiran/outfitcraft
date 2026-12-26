export const PREFERENCES_URL = "/api/preferences";

export type Preferences = {
  place: string | null;
  latitude: number | null;
  longitude: number | null;
  office_days: number[];
  repeat_after_days: number;
  folds_sleeves: boolean;
  for_weather: boolean;
};

export type Place = { name: string; latitude: number; longitude: number };
