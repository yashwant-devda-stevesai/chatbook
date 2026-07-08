import React from "react";
import "./App.css";
import { Routes, Route } from "react-router-dom";
import Dashboard from "./User/Dashboard/Dashboard";
import EmailVerification from "./Pages/EmailVerfication";
import Login from "./Pages/Login";
import LogOut from "./Pages/LogOut";
import ForgetPassword from "./Pages/ForgetPassword";
import ResetPassword from "./Pages/ResetPassword";
import ProtectedRoute from "./components/ProtectedRoute";
import Pricing from "./components/Pricing";

function App() {
  return (
    <div>
      <Routes>
        <Route path="/email-verification" element={<EmailVerification />} />
        <Route path="/login" element={<Login />} />
        <Route path="/logout" element={<LogOut />} />
        <Route path="/forget-password" element={<ForgetPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/" element={<Dashboard />} />

        {/* Protected Routes */}
        {/* <Route path="/" element={<ProtectedRoute element={Dashboard} />} /> */}
        <Route path="/pricing" element={<ProtectedRoute element={Pricing} />} />
      </Routes>
    </div>
  );
}

export default App;
