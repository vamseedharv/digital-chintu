import { API_BASE_URL as ENV_API_BASE_URL } from '@env';

/** AVD's host-loopback alias — see .env.example for why this isn't "localhost". */
const DEFAULT_API_BASE_URL = 'http://10.0.2.2:8000/api/v1';

export const API_BASE_URL = ENV_API_BASE_URL || DEFAULT_API_BASE_URL;
