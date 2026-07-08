import React, { useEffect, useState } from "react";
import Cookies from 'js-cookie'; // Import js-cookie
import google from "../assets/image/google.png";
import { useGoogleLogin } from '@react-oauth/google';
import axios from "axios";
import Swal from 'sweetalert2';
import Loading from "./Loading/Loading";
import { Link, useNavigate } from "react-router-dom";
import apiService from "../components/ApiService";

const Login = () => {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState(""); // Added for signup
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState({});
  const [submitted, setSubmitted] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);

  const navigate = useNavigate();

  useEffect(() => {
    const savedEmail = Cookies.get('email');
    const savedPassword = Cookies.get('password');
    if (savedEmail && savedPassword) {
      setEmail(savedEmail);
      setPassword(savedPassword);
      setRememberMe(true);
    }
  }, []);

  const handleGoogleSubmit = async (userData) => {
    try {
      const response = await axios.post(
        `${process.env.REACT_APP_BACKEND_URL}/askpdf/api/auth/google-signin/`,
        {
          email: userData.email,
          name: userData.name,
          sub: userData.sub,
        }
      );

      console.log("response", response);

      if (response.status === 200 || response.status === 201) {
        const { access_token, user } = response.data;
        console.log("access_token", access_token);
        console.log("user", user);
        const userDetails = { token: access_token, user: user };
        localStorage.setItem("userDetails", JSON.stringify(userDetails));

        Swal.fire({
          title: 'Success!',
          text: 'User logged in successfully.',
          icon: 'success',
          confirmButtonText: 'OK',
        });

        navigate('/'); // Redirect to home or dashboard
      }
    } catch (error) {
      console.error('Error during Google login:', error);
      Swal.fire({
        title: 'Error!',
        text: 'Failed to login with Google.',
        icon: 'error',
        confirmButtonText: 'OK',
      });
    }
  };


  const LoginWithGoogle = useGoogleLogin({
    onSuccess: async (tokenResponse) => {
      try {
        const res = await axios.get(
          "https://www.googleapis.com/oauth2/v3/userinfo",
          {
            headers: {
              Authorization: `Bearer ${tokenResponse.access_token}`,
            },
          }
        );
        console.log("res.data", res.data);
        handleGoogleSubmit(res.data);
      } catch (err) {
        console.error('Error fetching user info:', err);
      }
    },
    onError: (error) => console.error('Login Failed:', error),
  });


  const validate = () => {
    const newErrors = {};
    if (!email) newErrors.email = "Email is required.";
    if (!password) newErrors.password = "Password is required.";
    if (!isLogin && !username) newErrors.username = "Username is required."; // For signup
    return newErrors;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const validationErrors = validate();
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors);
      return;
    }

    setErrors({});
    setSubmitted(true);
    setIsLoading(true);

    try {
      const url = isLogin
        ? `askpdf/api/auth/login/`
        : `askpdf/api/auth/register/`;
      const data = isLogin ? { email, password } : { username, email, password };

      const response = await apiService.post(url, data);
      console.log("response", response);

      if (response && (response.status === 200 || response.status === 201)) {
        console.log("apna login", response);
        setIsLoading(false);
        const { access_token, user } = response.data;
        const userDetails = { token: access_token, user: user };
        localStorage.setItem("userDetails", JSON.stringify(userDetails));

        // Set cookies if "Remember Me" is checked
        if (rememberMe) {
          Cookies.set('email', email, { expires: 7 });
          Cookies.set('password', password, { expires: 7 });
        } else {
          Cookies.remove('email');
          Cookies.remove('password');
        }

        Swal.fire({
          title: 'Success!',
          text: isLogin ? 'User logged in successfully.' : 'User registered successfully.',
          icon: 'success',
          confirmButtonText: 'OK',
        }).then(() => {
          if (!isLogin) {
            navigate('/email-verification', { state: { email } });
          } else {
            navigate('/');
          }

          setIsLogin(false);
          setEmail("");
          setPassword("");
          if (!isLogin) setUsername("");
        });
      } else {
        throw new Error('Unexpected response status');
      }
    } catch (error) {
      setIsLoading(false);

      Swal.fire({
        title: 'Error!',
        text: error.response?.data?.error || 'An error occurred. Please try again later.',
        icon: 'error',
        confirmButtonText: 'OK',
      });
    }
  };

  return (
    <div className="fixed inset-0 bg-gray-500 bg-opacity-90 flex items-center justify-center z-50">
      {isLoading ? (
        <Loading />
      ) : (
        <div className="bg-white p-8 rounded-xl shadow-lg w-full max-w-md">
          <div className="flex justify-center mb-4">
            <button
              className={`w-1/2 py-3 mr-1 font-semibold tracking-[.25em] ${isLogin
                ? "bg-[#1776fc] text-white border border-[#1776fc] "
                : "bg-[#ffffff] text-[#1776fc] border border-[#1776fc]"
                }`}
              onClick={() => setIsLogin(true)}
            >
              LOGIN
            </button>
            <button
              className={`w-1/2 py-3 ml-1 font-semibold ${!isLogin
                ? "bg-[#1776fc] text-white border border-[#1776fc]"
                : "bg-[#ffffff] text-[#1776fc] border border-[#1776fc]"
                } tracking-[.25em] `}
              onClick={() => setIsLogin(false)}
            >
              SIGN UP
            </button>
          </div>
          <form
            onSubmit={handleSubmit}
          >
            <div className="mb-4">
              <input
                type="email"
                placeholder="Email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 p-2 py-3 w-full font-inherit border border-[#b7b7b7] border-l-[#09a2c8] rounded-sm outline-none"
              />
              {errors.email && (
                <p className="text-red-500 text-xs mt-1">{errors.email}</p>
              )}
            </div>
            {!isLogin && (
              <div className="mb-4">
                <input
                  type="text"
                  placeholder="Username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="mt-1 p-2 py-3 w-full font-inherit border border-[#b7b7b7] border-l-[#09a2c8] rounded-sm outline-none"
                />
                {errors.username && (
                  <p className="text-red-500 text-xs mt-1">{errors.username}</p>
                )}
              </div>
            )}

            <div className="mb-4">
              <input
                type="password"
                placeholder="Password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 p-2 py-3 w-full font-inherit border border-[#b7b7b7] border-l-[#09a2c8] rounded-sm outline-none"
              />
              {errors.password && (
                <p className="text-red-500 text-xs mt-1">{errors.password}</p>
              )}
              {isLogin && (
                <Link
                  to="/forget-password"
                  style={{ letterSpacing: "0.7px" }}
                  className="text-[##1d1d1d] text-xs float-right mt-1 hover:underline"
                >
                  Forget your password?
                </Link>
              )}
            </div>
            {isLogin && (
              <div className="mb-4 flex items-center">
                <input type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  id="remember"
                  className="mr-2" />
                <label htmlFor="remember" className="text-gray-700">
                  Remember me
                </label>
              </div>
            )}
            <button
              type="submit"
              className="w-full tracking-[.125em] hover:bg-[#1776fc] hover:text-white py-4 bg-gray-300 border-0 text-black cursor-pointer uppercase text-base tracking-wide font-semibold border border-gray-300"
            >
              SUBMIT HERE
            </button>
          </form>
          {isLogin && (
            <button
              onClick={() => LoginWithGoogle()}
              className="w-full mt-2 flex justify-center items-center py-3 hover:underline text-gray-700"
            >
              <img src={google} alt="Google" className="h-5 w-5 mr-2" />
              Log In with Google
            </button>
          )}
        </div>
      )}
    </div>
  );
};

export default Login;

