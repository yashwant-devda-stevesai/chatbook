import React, { useEffect, useState } from "react";
import Swal from "sweetalert2";
import { useLocation, useNavigate } from "react-router-dom";
import Login from "./Login";
import apiService from "../components/ApiService";

const EmailVerification = () => {

  const location = useLocation();
  const { email } = location.state || {};

  const [otp, setOtp] = useState(new Array(4).fill(""));
  const [isSubmitting, setIsSubmitting] = useState(false);
  const navigate = useNavigate();


  const handleChange = (element, index) => {
    if (isNaN(element.value)) return;
    setOtp([...otp.map((d, idx) => (idx === index ? element.value : d))]);

    // Focus on next input
    if (element.nextSibling) {
      element.nextSibling.focus();
    }
  };

  const handleSubmit = async () => {
    const otpCode = otp.join("");
    if (otpCode.length < 4) {
      Swal.fire({
        title: "Error!",
        text: "Please enter a valid 4-digit OTP.",
        icon: "error",
        confirmButtonText: "OK",
      });
      return;
    }

    setIsSubmitting(true);

    try {
      const response = await apiService.post(
        `askpdf/api/auth/verify-otp/`,
        { email: email, otp_code: otpCode }
      );

      if (response.status === 200) {
        Swal.fire({
          title: "Success!",
          text: "OTP verified successfully.",
          icon: "success",
          confirmButtonText: "OK",
        });

        navigate("/login");
      } else {
        Swal.fire({
          title: "Error!",
          text: "Invalid OTP. Please try again.",
          icon: "error",
          confirmButtonText: "OK",
        });
      }
    } catch (error) {
      Swal.fire({
        title: "Error!",
        text: "OTP verification failed. Please try again.",
        icon: "error",
        confirmButtonText: "OK",
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  const maskEmail = (email) => {
    const [name, domain] = email.split("@");
    const maskedName = name.length > 2 ? `${name.slice(0, 2)}****` : `${name[0]}****`;
    return `${maskedName}@${domain}`;
  };

  return (
    <div className="flex items-center justify-center min-h-screen bg-blue-50 p-4 sm:p-6 lg:p-8 xl:p-10">
      <div className="p-6 sm:p-8 md:p-10 lg:p-12 bg-white rounded-lg shadow-lg w-full max-w-xs sm:max-w-sm md:max-w-md lg:max-w-lg xl:max-w-xl">
        <h3 className="font-bold text-center text-xl sm:text-2xl md:text-3xl lg:text-4xl pb-2 capitalize text-gray-800">
          Email Verification
        </h3>
        <p className="text-center font-semibold text-xs sm:text-sm md:text-base lg:text-md text-green-700 mb-2">
          An OTP has been sent to <span className="font-bold">{maskEmail(email)}</span>
        </p>
        <p className="text-center font-bold text-xs sm:text-sm md:text-base lg:text-md text-gray-700 mb-6">
          Please enter OTP to verify
        </p>
        <div className="flex justify-center mb-6 gap-1 sm:gap-2 md:gap-3 lg:gap-4 pt-4 pb-2">
          {otp.map((data, index) => (
            <input
              key={index}
              type="text"
              maxLength="1"
              className="w-8 h-8 sm:w-10 sm:h-10 md:w-12 md:h-12 text-center text-sm sm:text-lg md:text-xl border-2 border-[#0cb6e0] focus:outline-none focus:border-[#578fff]"
              value={data}
              onChange={(e) => handleChange(e.target, index)}
              onFocus={(e) => e.target.select()}
            />
          ))}
        </div>
        <button
          onClick={handleSubmit}
          className="w-full py-2 sm:py-3 md:py-4 bg-gradient-to-r text-sm sm:text-lg md:text-xl font-medium uppercase no-underline mx-1 border border-[#09a2c8] tracking-wide transition-all duration-500 from-teal-400 to-blue-500 text-white hover:from-teal-500 hover:to-blue-600"
          disabled={isSubmitting}
        >
          {isSubmitting ? "Submitting..." : "Submit Now"}
        </button>
      </div>
    </div>
  );
};

export default EmailVerification;
