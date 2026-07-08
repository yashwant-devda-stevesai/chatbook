// ProtectedRoute.js
import React from 'react';
import { Navigate } from 'react-router-dom';
import { showAlert } from './sweetAlertHelper';

const ProtectedRoute = ({ element: Element, ...rest }) => {
    const userDetails = JSON.parse(localStorage.getItem('userDetails'));
    const token = userDetails?.token;  // Check if token exists
    const user = userDetails?.user;    // Check if user info exists

    if (!token || !user) {
        showAlert('Access Denied', 'You need to log in to access this page.', 'error', 'Login', (result) => {
            if (result.isConfirmed) {
                window.location.href = '/login';
            }
        });
        return <Navigate to="/login" />;
    }

    return <Element {...rest} />;
};

export default ProtectedRoute;
