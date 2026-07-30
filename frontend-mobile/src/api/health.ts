import { apiClient } from './client';

export interface Health {
  status: string;
  app_name: string;
  environment: string;
}

export const healthApi = {
  get: (): Promise<Health> => apiClient.get<Health>('/health'),
};
