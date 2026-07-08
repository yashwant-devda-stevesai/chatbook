import axios from 'axios';
import { showAlert } from './sweetAlertHelper';

const API_URL = process.env.REACT_APP_BACKEND_URL;

const axiosInstance = axios.create({
    baseURL: API_URL,
    headers: {
        'Content-Type': 'application/json',
    },
});

// Request interceptor to add token to headers
axiosInstance.interceptors.request.use(
    (config) => {
        // Retrieve and parse userDetails from localStorage
        const userDetailsString = localStorage.getItem("userDetails");
        if (userDetailsString) {
            try {
                const userDetails = JSON.parse(userDetailsString);
                if (userDetails && userDetails.token) {
                    config.headers['Authorization'] = `Bearer ${userDetails.token}`;
                }
            } catch (error) {
                console.error("Error parsing userDetails from localStorage:", error);
            }
        }
        return config;
    },
    (error) => {
        return Promise.reject(error);
    }
);


// Response interceptor for handling errors globally
axiosInstance.interceptors.response.use(
    (response) => response,
    (error) => {
        const { response } = error;
        console.log("response", response);

        // Check if there is a response from the server
        if (response) {
            // Handle HTTP errors with SweetAlert2
            switch (response.status) {
                case 401:
                    showAlert('Unauthorized', 'You need to log in.', 'error', 'OK', (result) => {
                        if (result.isConfirmed) {
                            window.location.href = '/login';
                        }
                    });
                    break;
                case 403:
                    showAlert('Forbidden', 'You do not have permission.', 'error');
                    break;
                case 404:
                    showAlert('Not Found', 'Resource not found.', 'error');
                    break;
                case 500:
                    showAlert('Server Error', 'Please try again later.', 'error');
                    break;
                default:
                    showAlert('Error', 'An error occurred. Please try again later.', 'error');
                    break;
            }
        } else {
            // Handle network errors
            showAlert('Network Error', 'Please check your internet connection.', 'error');
        }

        // Optionally, log errors to an external service
        // logErrorToService(error);

        return Promise.reject(error);
    }
);

export default axiosInstance;
