import React, { useState, useEffect, useRef, useContext } from "react";
import { BookContext } from "./contexts/BookContext";
import { ImageAndTextContext } from "./contexts/ImageAndTextContext";
import { ReactComponent as SendIcon } from "./icons/send.svg";
import { ReactComponent as CloseIcon } from "./icons/close.svg";
import { ReactComponent as DownArrowIcon } from "./icons/downArrow.svg";
import user from "../assets/image/user.png";
import { Link, useNavigate } from "react-router-dom";
import { AiOutlineLoading3Quarters } from "react-icons/ai";
import { marked } from "marked";
import DOMPurify from "dompurify";
import "./ChatBook.css";
import chatIcon from "./icons/chatIcon.png";

const sanitizeChat = (textArea) => {
  let text = "";
  let image = null;

  // Check if the textArea has children
  if (Array.isArray(textArea.props.children)) {
    text = textArea.props.children
      .map((child) => {
        if (typeof child === "object" && child.type === "img") {
          image = child.props.src; // Extract image source
          return ""; // Skip image for text message
        }
        return typeof child === "object" ? child.props.children : child;
      })
      .join("");
  } else {
    text = textArea.props.children;
  }

  return { text: text.trim() || "", image: image || null };
};

function ChatBook({ setSidebarVisibility, sidebarVisibility }) {
  // const [chats, setChats] = useState([
  //   {
  //     text: (
  //       <>
  //         <h2 className="text-xl font-bold text-base  border-l-[3px] border-l-[#09a2c8] pl-2 mb-4">
  //           Find Your Book
  //         </h2>
  //         <p>
  //           Lorem Ipsum is simply dummy text of the printing and typesetting
  //           industry. Lorem Ipsum has been the industry's standard dummy text
  //           ever since the 1500s.
  //         </p>
  //       </>
  //     ),
  //     sender: "bot",
  //   },
  // ]);
  const [chats, setChats] = useState([]);
  const [input, setInput] = useState("");
  const [showCommonSearches, setShowCommonSearches] = useState(true);
  const [isDropdownOpen, setDropdownOpen] = useState(false);
  const [loading, setLoading] = useState(false); // Add loading state
  const [isSending, setIsSending] = useState(false); //disable button
  const [imagePreview, setImagePreview] = useState(""); // Add state for image preview
  const languages = [
    "English",
    "Hindi",
    "Gujarati",
    "Marathi",
    "Bengali",
    "Telugu",
    "Tamil",
    "Kannada",
    "Odia",
    "Malayalam",
  ];

  const [showLanguagesOption, setShowLanguagesOption] = useState(false);
  const [selectedLanguage, setSelectedLanguage] = useState("English");

  const islogin = localStorage.getItem("userDetails");
  const navigate = useNavigate();

  const chatsEndRef = useRef(null);
  const textareaRef = useRef(null);

  const { selectedBook } = useContext(BookContext);

  const {
    selectedTextInput,
    setSelectedTextInput,
    selectedImage,
    setSelectedImage,
    setSelectedInputOnly,
    selectedInputOnly,
  } = useContext(ImageAndTextContext);

  useEffect(() => {
    if (selectedImage && selectedImage.Image) {
      setImagePreview(selectedImage.Image);
    }
  }, [selectedImage]);

  useEffect(() => {
    chatsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chats]);

  const handleSend = async () => {
    setLoading(true)
    if (input.trim() || imagePreview) {
      setIsSending(true); // Disable the send button when sending the message
      const textArea = (
        <>
          {input && <p>{input}</p>}
          {imagePreview && (
            <img
              src={imagePreview}
              alt="Selected Area"
              className="max-w-[200px] max-h-[200px]"
            />
          )}
        </>
      );

      const { text, image } = sanitizeChat(textArea);

      const newMessages = [
        ...chats,
        {
          text: text,
          image: image,
          sender: "user",
          lang: selectedLanguage,
        },
      ];

      setChats(newMessages);
      setInput("");
      setImagePreview("");

      const lastFourChats = chats.slice(-24);

      const formData = new FormData();
      formData.append("message", input);
      formData.append("book_name", selectedBook.name);
      formData.append("language", selectedLanguage);
      formData.append("chat_history", JSON.stringify(lastFourChats));

      if (selectedImage && selectedImage.Image) {
        formData.append("image_path", selectedImage.Image || null);
        formData.append("page_no", selectedImage.page || null);
        setSelectedImage(null); // Reset selectedImage after sending
      }

      // Retrieve token from localStorage
      const userDetailsString = localStorage.getItem("userDetails");
      let token = "";
      if (userDetailsString) {
        try {
          const userDetails = JSON.parse(userDetailsString);
          if (userDetails && userDetails.token) {
            token = userDetails.token;
          }
        } catch (error) {
          console.error("Error parsing userDetails from localStorage:", error);
        }
      }

      try {
        const response = await fetch(
          `${process.env.REACT_APP_BACKEND_URL}api/conversation/`,
          {
            method: "POST",
            headers: {
              "ngrok-skip-browser-warning": "true",
              Authorization: `Bearer ${token}`,
            },
            body: formData,
          }
        );

        // Add an initial empty message for the assistant
        //  setChats((prevChats) => [
        //   ...prevChats,
        //   { text: "Please Login ,You need to login to access this chat", sender: "assistant" },
        // ]);

        console.log(response, "responseresponse");
        console.log(response.body, "responseresponse bodyyyyyyy");
        // if(!response.formData.access_token){
        // setTimeout(()=>{
        // navigate('/login')
        // },5000)
        // }else{
          if (response.status === 403 ) {
            setChats([
              ...newMessages,
              {
                text: 'You have reached your question limit for this subscription.',
                image: null,
                sender: "assistant",
              },
            ]);
          }

          const reader = response.body.getReader();
          const decoder = new TextDecoder();
          let textBuffer = "";

          const readStream = async () => {
            const { done, value } = await reader.read();
            if (done) {
              return;
            }

            textBuffer += decoder.decode(value, { stream: true });
            const lines = textBuffer.split("\n");

            for (let i = 0; i < lines.length - 1; i++) {
              let line = lines[i].trim();
              console.log(line,'line')
              line = line.slice("data: ".length);

            //   if (line) {
            //     setChats((prevChats) => {
            //       const lastMessage = prevChats[prevChats.length - 1];
            //       console.log(lastMessage,'lastMessage')
            //       const updatedLastMessage = {
            //         ...lastMessage,
            //         text: lastMessage + line,
            //       };
            //       return [...prevChats.slice(0, -1), updatedLastMessage];
            //     });
            //   }
            // }
if (line) {
              try {
                // Parse the JSON string to extract the content
                const parsedData = JSON.parse(line);
                console.log(parsedData, "parsedData");

                const content = parsedData?.content || ""; // Extract content safely
                  console.log(content, "content");
                setChats((prevChats) => {
                  const lastMessage = prevChats[prevChats.length - 1];
                  // console.log(lastMessage, "lastMessage");
            
                  // Update the last message with the new content
                  const updatedLastMessage = {
                    ...lastMessage,
                    text: lastMessage.text + content, // Append the content
                    sender: "assistant",
                  };
            
                  return [...prevChats.slice(0, -1), updatedLastMessage];
                });
              } catch (error) {
                console.error("Failed to parse line:", error);
              }
}}
            textBuffer = lines[lines.length - 1];
            readStream();
          };

        setChats((prevChats) => [
          ...prevChats,
          {
            text: "",
            image: null,
            sender: "assistant",
          },
        ]);

        await readStream();
        setLoading(false);

        // }
      } catch (error) {
        console.error("Error in chat API:", error);
        setChats([
          ...newMessages,
          {
            text: "Sorry, something went wrong.",
            image: null,
            sender: "assistant",
            lang: selectedLanguage,
          },
        ]);
        setLoading(false);
      }finally {
        setIsSending(false); // Re-enable the send button after receiving a response
      }
    }
  };

  const handleChangeLanguage = (lang) => {
    localStorage.setItem("language", lang);
    setSelectedLanguage(lang || "English");
  };

  const toggleDropdown = () => setDropdownOpen(!isDropdownOpen);
  const handleLanguageToggle = () =>
    setShowLanguagesOption(!showLanguagesOption);

  const handleInputChange = (e) => {
    setInput(e.target.value);
    adjustTextareaHeight();
  };

  const adjustTextareaHeight = () => {
    const textarea = textareaRef.current;
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 150)}px`;
  };

  useEffect(() => {
    // Retrive saved chats form localStorage
    try {
      const savedChats = localStorage.getItem("Chats");
      if (savedChats) {
        setChats(JSON.parse(savedChats));
      }
    } catch (error) {
      console.error(
        "Failed to retrieve or parse chats from localStorage:",
        error
      );
    }

    // Retrive saved language form localStorage
    try {
      const savedLanguage = localStorage.getItem("language");
      if (savedLanguage) {
        setSelectedLanguage(savedLanguage);
      }
    } catch (error) {
      console.error(
        "Failed to retrieve or parse chats from localStorage:",
        error
      );
    }
  }, []);

  useEffect(() => {
    if (chats.length > 0) {
      try {
        const lastTenChats = chats.slice(-4);
        const chatsToSave = JSON.stringify(lastTenChats);
        localStorage.setItem("Chats", chatsToSave);
      } catch (error) {
        console.error("Failed to save chats to localStorage:", error);
      }
    }
  }, [chats]);

  const speakMessage = (text) => {
    const removedHTML = text.replace(/<\/?p>/g, ""); // Remove HTML tags
    const hasEnglishChars = /[a-zA-Z]/.test(removedHTML); // Check for English characters
    const lang = hasEnglishChars ? "en-US" : "hi-IN"; // Determine language based on presence of English characters

    console.log(lang, "Detected language");

    const utterance = new SpeechSynthesisUtterance(removedHTML);
    utterance.lang = lang; // Set the detected language for speech synthesis

    window.speechSynthesis.speak(utterance);
  };

  return (
    <>
      <div
        className={`transitionClass customPosition md:w-1/2 ${
          sidebarVisibility ? "lg:w-2/5" : "lg:w-1/2"
        }`}
      >
        <div className="bg-white text-white px-2 w-full h-screen shadow-lg flex flex-col border rounded-t-lg ">
          <div className="border mt-1 relative flex justify-between items-center p-2 bg-[#efefef] border-b border-[#babbbb] rounded-t-lg">
            <div className="w-14 h-14 bg-[#efefef] text-center rounded-md flex justify-center items-center shadow-md">
              <img
                src={`${process.env.REACT_APP_BACKEND_URL}${selectedBook.image}`}
                alt="Book Cover"
                className="w-12 h-12 rounded-lg"
              />
            </div>
            <div className="md:ml-4">
              <div className="text-base font-bold text-black text-lg capitalize">
                {selectedBook.name || "Book Name not found"}
              </div>
              {/* <div className="text-gray-400 text-sm font-medium">{selectedBook.author || "Author Name not found"}</div> */}
            </div>

            <div className="ml-auto relative hidden md:block">
              {islogin && (
                <div
                  className="w-12 h-12 text-center rounded-full flex justify-center items-center shadow-md cursor-pointer"
                  onClick={toggleDropdown}
                >
                  <img
                    src={user} // Replace with the actual profile image URL
                    alt="Profile"
                    className="w-12 h-12 rounded-full"
                  />
                </div>
              )}
              {isDropdownOpen && (
                <div className="absolute right-0 mt-2 w-48 bg-white border border-gray-300 rounded-md shadow-lg z-50">
                  <ul className="py-1">
                    <li className="border-b border-gray-300">
                      <Link
                        to="#"
                        className="block px-4 py-2 text-black text-sm capitalize font-medium mb-2.5 hover:bg-gray-100"
                      >
                        Profile
                      </Link>
                    </li>
                    <li className="border-b border-gray-300">
                      <Link
                        to="/pricing"
                        className="block px-4 py-2 text-black text-sm capitalize font-medium mb-2.5 hover:bg-gray-100"
                      >
                        Subscription
                      </Link>
                    </li>
                    <li>
                      <Link
                        to="/logout"
                        className="block px-4 py-2 text-black text-sm capitalize font-medium hover:bg-gray-100"
                      >
                        Log out
                      </Link>
                    </li>
                  </ul>
                </div>
              )}
            </div>
          </div>

          <div className="border  flex-1 overflow-y-auto custom-scrollbar">
            <div className="flex-1 overflow-y-auto mb-4 custom-scrollbar">
              {Array.isArray(chats) ? (
                chats.map((chat, index) => {
                  let content;

                  if (chat.sender === "assistant") {
                    const plainText = DOMPurify.sanitize(
                      marked.parse(chat.text)
                    );

                    content = (
                      <div>
                        <div
                          className="text-black font-normal text-sm ml-2 leading-[25px]"
                          dangerouslySetInnerHTML={{ __html: plainText }}
                        />
                        <button
                          onClick={() => speakMessage(plainText, chat.lang)}
                        >
                          Speak
                        </button>
                      </div>
                    );
                  } else {
                    content = (
                      <div className="text-black font-normal text-sm ml-2 leading-[25px]">
                        {chat.text}
                        {chat.image && (
                          <img
                            src={chat.image}
                            alt="Chat"
                            className="max-w-[200px] max-h-[200px] mt-2"
                          />
                        )}
                      </div>
                    );
                  }

                  return (
                    <div
                      key={index}
                      className={`my-2 flex ${
                        chat.sender === "user" ? "justify-end" : "justify-start"
                      }`}
                    >
                      <span
                        className={`inline-block px-2 py-2 rounded-lg break-words whitespace-pre-wrap ${
                          chat.sender === "user"
                            ? "bg-sky-100/100 ml-14 mr-2"
                            : "bg-[#e4e4e4] ml-2 mr-14"
                        }`}
                      >
                        {content}
                      </span>
                    </div>
                  );
                })
              ) : (
                <p>Loading chats...</p>
              )}
            </div>

            {loading && (
              <div className="flex mb-2 px-2 py-2 rounded-lg bg-[#e4e4e4] ml-2 mr-14">
                <AiOutlineLoading3Quarters
                  color="black"
                  className="w-9 h-8 animate-spin mr-2"
                />
                <span className="text-black">Loading...</span>
              </div>
            )}
            <div ref={chatsEndRef} />
          </div>

          {/* <div className="flex items-center  mb-4 ml-2 border border-[#0cb0d8] rounded-full">
             <input
            type="text"
            placeholder="Type your message here..."
            className="flex-1 py-4 px-4 bg-[rgb(240,240,240)] text-black rounded-l-full focus:outline-none"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
            if (e.key === "Enter") {
              handleSend();
            }
             }}
         
                    />
                  {imagePreview && (
                      <div className="flex items-center mb-4">
                        <img
                          src={imagePreview}
                          alt="Selected Area"
                          className="max-w-[200px] max-h-[200px] rounded-lg border border-[#babbbb]"
                        />
                        <button
                          onClick={() => setImagePreview("")}
                          className="ml-2 p-2 bg-red-500 text-white rounded-lg"
                        >
                          Remove
                        </button>
                      </div>
                    )}
                    <button
                      className="bg-[#09a2c8] hover:bg-[#09b3c8]  p-4 px-6 rounded-r-full"
                      onClick={handleSend}
                    >
                      <SendIcon />
                    </button>
                    <div></div>
                  </div> */}
          <div className="border flex flex-col mb-4 rounded-b-2xl">
            {imagePreview && (
              <div className="inline-flex items-center mb-2">
                <div className="relative">
                  <img
                    src={imagePreview}
                    alt="Selected Area"
                    className="max-w-[100px] max-h-[100px] rounded-lg border border-[#babbbb]"
                  />
                  <button
                    onClick={() => setImagePreview("")}
                    className="absolute top-0 right-0 mt-0.5 mr-0.5 bg-gray-500 hover:bg-gray-600 text-white rounded-lg"
                  >
                    <CloseIcon />
                  </button>
                </div>
              </div>
            )}

            <div className="p-2 sm:p-4 bg-gray-50 dark:bg-gray-750">
              <div className="flex items-center mb-2">
                <button
                  onClick={handleLanguageToggle}
                  className="rounded-full bg-gray-200 dark:bg-gray-700 text-gray-800 dark:text-gray-200 transition-all duration-300 hover:scale-110 transform mr-1"
                >
                  <DownArrowIcon />
                </button>
                <span className="text-sm text-gray-800 dark:text-gray-400 font-medium">
                  Selected Language: {selectedLanguage}
                </span>
              </div>

              {/* Conditional rendering with transition effect */}
              <div
                className={`transition-all duration-300 overflow-hidden ${
                  showLanguagesOption
                    ? "max-h-[100px] opacity-100"
                    : "max-h-0 opacity-0"
                }`}
              >
                <div className="flex flex-wrap gap-2">
                  {languages.map((lang) => (
                    <button
                      key={lang}
                      onClick={() => handleChangeLanguage(lang)}
                      className={`px-3 py-1 rounded-full text-xs sm:text-sm font-medium transition-colors duration-200 ${
                        selectedLanguage === lang
                          ? "bg-blue-500 text-white"
                          : "bg-gray-200 text-gray-700 hover:bg-gray-300 dark:bg-gray-700 dark:text-gray-300 dark:hover:bg-gray-600"
                      }`}
                    >
                      {lang}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="flex items-center border border-[#1776fc] bg-[rgb(240,240,240)] border rounded-2xl">
              <textarea
                ref={textareaRef}
                placeholder="Type your message..."
                className="flex-1 py-4 px-4 bg-[rgb(240,240,240)] text-black border rounded-2xl focus:outline-none resize-none overflow-y-auto"
                value={input}
                onChange={handleInputChange}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    handleSend();
                  }
                }}
                rows={1}
              />
              <button
                className="bg-[#1776fc] hover:bg-[#000000] p-2 px-2 mx-1 rounded-full"
                onClick={handleSend}
                disabled={isSending} // 
              >
                <SendIcon />
              </button>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}

export default ChatBook;
