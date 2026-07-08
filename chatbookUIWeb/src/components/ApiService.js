import axios from 'axios';
import axiosInstance from './AxiosInstance.js';

const apiService = {
    async get(endpoint, headers = {}) {
        try {
            const response = await axiosInstance.get(`${process.env.REACT_APP_BACKEND_URL}/${endpoint}`, {
                headers: {
                    ...headers,
                },
            });

            console.log("responseAPI", response);
            return response;
        } catch (error) {
            console.error('Error in GET request:', error);
            throw error;
        }
    },

    async post(endpoint, data, headers = {}) {
        try {
            const response = await axiosInstance.post(endpoint, data, {
                headers: {
                    ...headers,
                },
            });
            return response;
        } catch (error) {
            console.error('Error in POST request:', error);
            throw error;
        }
    },

    async put(endpoint, data, headers = {}) {
        try {
            const response = await axiosInstance.put(endpoint, data, {
                headers: {
                    ...headers,
                },
            });
            return response;
        } catch (error) {
            console.error('Error in PUT request:', error);
            throw error;
        }
    },

    async delete(endpoint, headers = {}) {
        try {
            const response = await axiosInstance.delete(endpoint, {
                headers: {
                    ...headers,
                },
            });
            return response;
        } catch (error) {
            console.error('Error in DELETE request:', error);
            throw error;
        }
    },

    async postFormData(endpoint, formData, headers = {}) {
        console.log("formData", formData);
        console.log("headers", headers);

        // Log the FormData content
        const logFormData = (formData) => {
            for (let [key, value] of formData.entries()) {
                console.log(`${key}: ${value}`);
            }
        };

        logFormData(formData); // Log formData before sending
        try {
            const response = await axiosInstance.post(endpoint, formData, {
                headers: {
                    ...headers,
                },
            });
            return response;
        } catch (error) {
            console.error('Error in FormData POST request:', error);
            throw error;
        }
    },
};

export default apiService;
