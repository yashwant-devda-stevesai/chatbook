  import React, { useEffect, useState } from "react";
  import { useLocation, useNavigate } from "react-router-dom";
  import apiService from "./ApiService";
  import axiosInstance from "./AxiosInstance";
import axios from "axios";

  const Pricing = () => {
    const [selectedPlan, setSelectedPlan] = useState(null);
    const [showPlans, setShowPlans] = useState(null);
    const [isYearly, setIsYearly] = useState(false); // Use boolean for toggle
    const location = useLocation();
    const navigate = useNavigate();
    const { selectedBook } = location.state || {};

      // Redirect if selectedBook is not available
      useEffect(() => {
        if (!selectedBook) {
          navigate("/"); // Redirect to home or previous page
        }
      }, [selectedBook, navigate]);
      // console.log(selectedPlan,'selectedPlan')

      const data = {
        name: 'Vikas',
        amount: 1,
        number: '9999999999',
        MUID: "MUID" + Date.now(),
        transactionId: 'T' + Date.now(),
    }
    
      const handlePlanSelect = async (plan) => {
        console.log(plan,'plan')
        let res = await axios.post('http://localhost:8000/order', { ...data }).then(res => {

          console.log(res.data)
          if (res.data && res.data.data.instrumentResponse.redirectInfo.url) {
              window.location.href = res.data.data.instrumentResponse.redirectInfo.url;
          }
      })
          .catch(error => {
              console.error(error);
          });
        // const selected = showPlans.plans.find((plan) => plan.id === planId);
        // setSelectedPlan(selected);
      };
    
      const handlePayment = () => {
        // navigate("/payment", { state: { selectedPlan, isYearly } });
      };
    
      const customHeaders = {
        "ngrok-skip-browser-warning": "true",
      };
    
      useEffect(() => {
        const fetchBookPlans = async () => {
          if (!selectedBook) return; // Avoid fetching if no selected book
          try {
            const response = await apiService.get(
              `askpdf/api/book/${selectedBook.id}/`,
              customHeaders
            );
    
            if (response.status === 200) {
              setShowPlans(response.data);
            } else {
              // Handle response that is not OK
              console.error("Failed to fetch plans:", response.statusText);
            }
          } catch (error) {
            console.error("Error fetching book plans:", error);
          }
        };
    
        fetchBookPlans();
      }, [selectedBook]);
    
      // Check if selectedBook is undefined before rendering
      if (!selectedBook) {
        return null; // or return a loading spinner, or an error message
      }
    
    return (
      <div className="text-center">
        <section className="bg-[#353f49] text-white h-[60vh] flex flex-col justify-center items-center relative">
          <div className="flex flex-col md:flex-row justify-center items-center mx-auto p-2">
            <div className="w-full p-2 border border-white border-opacity-50 rounded-lg">
              <img
                src={`${process.env.REACT_APP_BACKEND_URL}/${selectedBook.image}`}
                alt={selectedBook.name}
                className="w-full h-auto max-h-[40vh] object-cover"
              />
            </div>
            <div className="mt-3 md:mt-0 md:ml-4 text-left">
              <p className="text-lg sm:text-xl md:text-2xl font-bold mb-2 capitalize whitespace-nowrap overflow-hidden text-ellipsis">
                {selectedBook.name}
              </p>
              <p className="text-md sm:text-lg md:text-xl font-medium tracking-wide capitalize">
                {selectedBook.auther_name}
              </p>
            </div>
          </div>

          {/* Plan Selector */}
          <div className="absolute w-full -bottom-8 flex justify-center">
            <ul className="flex w-auto justify-around border-b border-gray-200 bg-white rounded-full shadow-sm py-2 px-6">
              <li
                onClick={() => setIsYearly(false)}
                className={`cursor-pointer py-3 px-5 w-full text-center mx-2 font-semibold text-gray-900 text-base rounded-full hover:bg-[#0cb6e0] hover:text-white ${
                  !isYearly ? "bg-[#1776fc] text-white" : "bg-gray-200"
                }`}
              >
                Monthly
              </li>
              <li
                onClick={() => setIsYearly(true)}
                className={`cursor-pointer py-3 px-5 w-full text-center mx-2 font-semibold text-gray-900 text-base rounded-full hover:bg-[#0cb6e0] hover:text-white ${
                  isYearly ? "bg-[#1776fc] text-white" : "bg-gray-200"
                }`}
              >
                Annually
              </li>
            </ul>
          </div>
        </section>

        <div class="tab-content bg-[#f7fdff] py-[90px] pt-30 pb-5">
        <div className="flex justify-around items-center gap-4 max-w-[1024px] mx-auto">
        {showPlans &&
              showPlans.plans
                .filter((plan) =>
                  isYearly
                    ? plan.duration === "Yearly"
                    : plan.duration === "Monthly"
                )
                .map((plan, index) => (
                  <div
                    key={index}
                    onClick={() => handlePlanSelect(plan.id)}
                    className={`flex ${
                          plan.plan_type === "Learner" ? "mb-4 pt-10" : ""
                        } flex-col justify-center items-center bg-white p-6 rounded-lg shadow-md transform transition-transform duration-300 hover:translate-y-[-10px] w-1/3 ${
                          plan.plan_type === "Learner" ? "border-t-4 border-blue-500" : ""
                        }`}
                  >
                    <h2 className="text-3xl font-bold text-black mb-2">
                      {plan.plan_type}
                    </h2>
                    <p className="text-blue-600 text-4xl font-bold mb-2">
                    ₹ {plan.price}
                    </p>
                    <ul className="list-none text-gray-600 mb-4">
                    <li key={index} className="py-2 border-b border-gray-200">
                      Ask {plan.questions_per_month} questions {" "}
                      {plan.duration.toLowerCase()}
                      </li>
                      <li key={index} className="py-2 border-b border-gray-200">
                      {plan.plan_type === "Basic" ? "50 Pages You Can Read" : "You'll get full access to the entire book"} 
                      </li>
                      <li key={index} className="py-2 border-b border-gray-200">
                      Crop images and ask questions directly from Chat bot
                      </li>
                    
                      </ul>

                
                    {plan.plan_type === "Basic" ? (
                  <button
                    disabled
                    className="block py-3 w-full px-6 bg-gray-300 text-gray-500 text-center rounded-full font-medium cursor-not-allowed"
                  >
                    Active Plan
                  </button>
                ) : (
                  <button
                    onClick={(e)=>handlePlanSelect(plan)}
                    className="block w-full py-3 px-6 bg-blue-500 text-white text-center rounded-full font-medium transition-colors duration-300 hover:bg-[#FFB500]"
                  >
                  Buy Now
                  </button>
                )}
                  </div>
                ))}
          </div>
        </div>
      </div>
    );
  };

  export default Pricing;
