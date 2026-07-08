import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import Cookies from 'js-cookie';
import Swal from 'sweetalert2';

const LogOut = () => {
  const navigate = useNavigate();

  useEffect(() => {
    localStorage.clear(); // Clears all localStorage
    sessionStorage.clear(); // Clears all sessionStorage

    // Clear cookies if stored
    Cookies.remove('email');
    Cookies.remove('password');
    Cookies.remove('token'); // In case token is stored in cookies

    // Navigate to login page after clearing
    navigate("/login");

    // Display a logout success alert
    Swal.fire({
      title: 'Logged Out!',
      text: 'You have been logged out successfully.',
      icon: 'info',
      confirmButtonText: 'OK',
    });
  }, [navigate]);

  return null;
};


export default LogOut;
