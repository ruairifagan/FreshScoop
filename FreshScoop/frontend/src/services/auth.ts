import axios, { AxiosError } from 'axios';
import Cookies from 'js-cookie';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8090';

console.log('API URL configured as:', API_URL);

export interface LoginCredentials {
  email: string;
  password: string;
}

export interface RegisterData {
  name: string;
  email: string;
  password: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
}

export interface User {
  id: number;
  email: string;
  name: string;
  is_active: boolean;
  is_admin: boolean;
}

// Define an interface for the error response
interface ErrorResponse {
  detail?: string;
  [key: string]: any;
}

class AuthService {
  async login(credentials: LoginCredentials): Promise<AuthResponse> {
    console.log('Attempting to login with API URL:', API_URL);
    try {
      // First check if the API is available with a health check
      try {
        console.log('Testing API connection...');
        const healthCheck = await axios.get(`${API_URL}/health`, { timeout: 5000 });
        console.log('API health check result:', healthCheck.data);
      } catch (error: unknown) {
        // If health check fails, the API is likely down
        const healthError = error as Error;
        console.error('API health check failed:', healthError);
        throw new Error(`Cannot connect to API server at ${API_URL}. Please ensure the backend is running.`);
      }
      
      console.log('Sending login request to:', `${API_URL}/api/auth/login`);
      const response = await axios.post(`${API_URL}/api/auth/login`, credentials, {
        headers: {
          'Content-Type': 'application/json',
        },
        timeout: 10000, // 10 second timeout
      });

      console.log('Login response:', response.data);
      
      if (response.data && response.data.access_token) {
        console.log('Setting token cookie:', response.data.access_token);
        Cookies.set('token', response.data.access_token, {
          expires: 1, // 1 day
          secure: process.env.NODE_ENV === 'production',
          sameSite: 'strict'
        });
        
        // Verify token was set correctly
        const storedToken = Cookies.get('token');
        console.log('Stored token:', storedToken);
      }
      return response.data;
    } catch (err: unknown) {
      const error = err as AxiosError;
      console.error('Login error details:', error);
      if (error.response) {
        // The request was made and the server responded with a status code
        // that falls out of the range of 2xx
        console.error('Response data:', error.response.data);
        console.error('Response status:', error.response.status);
        console.error('Response headers:', error.response.headers);
        
        // Type checking for error.response.data
        const errorData = error.response.data as ErrorResponse;
        throw new Error(errorData.detail || 'Login failed');
      } else if (error.request) {
        // The request was made but no response was received
        console.error('No response received, request details:', error.request);
        throw new Error('Unable to connect to server. Please try again later.');
      } else {
        // Something happened in setting up the request that triggered an Error
        console.error('Error message:', error.message);
        throw new Error('An unexpected error occurred');
      }
    }
  }

  async register(data: RegisterData): Promise<User> {
    const response = await axios.post(`${API_URL}/api/auth/register`, data);
    return response.data;
  }

  async logout(): Promise<void> {
    try {
      // Call the logout endpoint to invalidate the token on the server side
      await axios.post(`${API_URL}/api/auth/logout`, {}, {
        headers: {
          ...this.getAuthHeader()
        }
      });
    } catch (error) {
      console.error('Error during logout:', error);
    } finally {
      // Always clear the token and user data locally, even if the server request fails
      Cookies.remove('token');
      localStorage.removeItem('user');
    }
  }

  getToken() {
    const token = Cookies.get('token');
    console.log('Getting token:', token ? 'Token exists' : 'No token found');
    return token;
  }

  isAuthenticated() {
    const isAuth = !!this.getToken();
    console.log('Is authenticated:', isAuth);
    return isAuth;
  }

  async fetchCurrentUser(): Promise<User | null> {
    try {
      const token = this.getToken();
      console.log('Token for auth request:', token ? `${token.substring(0, 10)}...` : 'null');
      
      if (!token) {
        console.log('No token found, returning null');
        return null;
      }
      
      console.log('Making auth request with token');
      const response = await axios.get(`${API_URL}/api/auth/me`, {
        headers: {
          Authorization: `Bearer ${token}`
        },
        timeout: 8000 // 8 second timeout
      });
      
      // Store user data in localStorage for future use
      console.log('User data received:', response.data);
      localStorage.setItem('user', JSON.stringify(response.data));
      
      return response.data;
    } catch (error) {
      console.error('Error fetching current user:', error);
      // If fetching fails, clear local auth state to prevent using invalid tokens
      localStorage.removeItem('user');
      return null;
    }
  }

  getCurrentUser(): User | null {
    const token = this.getToken();
    if (!token) return null;
    
    // Try to get cached user data from localStorage
    const userData = localStorage.getItem('user');
    if (userData) {
      try {
        return JSON.parse(userData);
      } catch (error) {
        console.error('Error parsing user data:', error);
        localStorage.removeItem('user');
        return null;
      }
    }
    
    // If no cached data or parsing failed, return null
    // This will trigger fetchCurrentUser() to be called
    return null;
  }

  // Add authorization header to requests
  getAuthHeader() {
    const token = this.getToken();
    return token ? { Authorization: `Bearer ${token}` } : {};
  }

  isAdmin(): boolean {
    const user = this.getCurrentUser();
    return !!user && user.is_admin === true;
  }

  async refreshSession(): Promise<boolean> {
    try {
      console.log('Attempting to refresh session token');
      const currentToken = this.getToken();
      
      if (!currentToken) {
        console.log('No token to refresh');
        return false;
      }
      
      // Call the token refresh endpoint
      const response = await axios.post(`${API_URL}/api/auth/refresh`, {}, {
        headers: {
          Authorization: `Bearer ${currentToken}`
        },
        timeout: 8000 // 8 second timeout
      });
      
      if (response.data && response.data.access_token) {
        console.log('Setting new refreshed token');
        Cookies.set('token', response.data.access_token, {
          expires: 1, // 1 day
          secure: process.env.NODE_ENV === 'production',
          sameSite: 'strict'
        });
        return true;
      }
      
      return false;
    } catch (error) {
      console.error('Failed to refresh session:', error);
      return false;
    }
  }
}

export const authService = new AuthService(); 