import React, { useState, useContext, useEffect } from "react";
import { PdfContext } from "./contexts/PdfContext";
import ReadmyBook from "./icons/logo.png";
import check from "./icons/check.png";
import arrow from "./icons/arrow.png";
import { FaSearch } from "react-icons/fa";
import { IoAddCircleOutline } from "react-icons/io5";
import { MdArrowOutward, MdDelete } from "react-icons/md";
import { BookContext } from "./contexts/BookContext";
import Login from "../Pages/Login"; // Import the Modal component
import { useNavigate } from "react-router-dom";
import { ReactComponent as CloseIcon } from "./icons/close.svg";
import "./Sidebar.css"
import apiService from "./ApiService";

function Sidebar({ setSidebarVisibility, sidebarVisibility }) {
  const [books, setBooks] = useState([]);
  const { selectedBook, setSelectedBook } = useContext(BookContext);
  const [activeButton, setActiveButton] = useState("all");
  const [myBooks, setMyBooks] = useState([]);
  const [searchQuery, setSearchQuery] = useState("");
  const { selectPdfFile } = useContext(PdfContext);
  const [showPricing, setShowPricing] = useState(false);
  const islogin = localStorage.getItem("userDetails")
  const navigate = useNavigate()

  const customHeaders = {
    'ngrok-skip-browser-warning': 'true',
  };

  useEffect(() => {
    const fetchBooks = async () => {
      try {
        const response = await apiService.get('/books/', customHeaders);
        const data = response.data;
        setBooks(data.books);

        if (data.books.length > 0) {
          const retrivedBookName = localStorage.getItem("bookName") || "";

          if (!retrivedBookName) {
            const firstBook = data.books[0];
            setSelectedBook(firstBook);
            selectPdfFile(firstBook.pdf);
          } else {
            const selectedBook = data.books.find(book => book.name === retrivedBookName);
            if (selectedBook) {
              setSelectedBook(selectedBook);
              selectPdfFile(selectedBook.pdf);
            }
          }
        }
      } catch (error) {
        console.error('Error fetching books:', error);
      }
    };

    fetchBooks();
  }, []);

  const handleBookClick = (book) => {
    localStorage.setItem("bookName", book.name);
    localStorage.setItem("bookPDF", book.pdf);

    setSelectedBook(book);
    selectPdfFile(book.pdf);
  };

  const handleButtonClick = (button) => {
    setActiveButton(button);
  };

  const handleAddBook = (book) => {

    // if (!myBooks.some((myBook) => myBook.name === book.name)) {
    //   setMyBooks([...myBooks, book]);
    // }
    navigate('pricing',{ state: {selectedBook: book } })
  };

  const handleDeleteBook = (bookName) => {
    setMyBooks(myBooks.filter((book) => book.name !== bookName));
  };

  const filteredBooks = (books || []).filter((book) =>
    book.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const displayBooks = activeButton === "all" ? filteredBooks : myBooks || [];

  return (
    <>
      {sidebarVisibility ? (
        <div className="bg-white px-4 h-screen Position w-auto lg:w-1/5">
          <div className="hidden lg:block">
            <img
              src={ReadmyBook}
              alt="Sidebar Header"
              className="w-full h-auto mb-4"
            />
          </div>
          <div className="flex justify-between items-center lg:hidden">
          <div className="w-full h-auto mb-4 mt-2 w-[240px]">
              <img
                src={ReadmyBook}
                alt="Sidebar Header"
                className=""
              />
            </div>
                     <button
              className="mt-2 flex items-center justify-center w-6 h-6 mb-5 rounded-full bg-gray-500 text-white hover:bg-gray-600 focus:outline-none focus:ring-2 focus:ring-black-400"
              onClick={() => setSidebarVisibility(!sidebarVisibility)}
            >
              <CloseIcon className="w-6 h-6" />
            </button>
          </div>

          <div className="flex flex-row md:space-y-0 md:space-x-2">
            <div
              className={`flex items-center justify-between py-2  px-2 rounded-sm w-full ${activeButton === "all"
                ? "bg-[hsl(0,0%,79.53%)] text-black font-semibold"
                : "bg-[#efefef] text-black font-semibold"
                } hover:bg-[hsl(0,0%,79.53%)]`}
              onClick={() => handleButtonClick("all")}
            >
              <span className="ml-2">All books</span>
              {/* <img src={arrow} alt="Arrow" /> */}
            </div>
            <div
              className={`flex items-center justify-between py-2 px-4 rounded-sm w-full ${activeButton === "my" ? "bg-[hsl(0,0%,79.53%)] text-black font-semibold" : "bg-[#efefef] text-black font-semibold"
                } hover:bg-[hsl(0,0%,79.53%)]`}
              onClick={() => handleButtonClick("my")}
            >
              <span>My books</span>
              {/* <img src={arrow} alt="Arrow" /> */}
            </div>
          </div>

          <div className="mt-4 flex items-center border border-[#efefef] rounded-full">
            <input
              type="text"
              placeholder="Search..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full border px-4 h-10 rounded-l-full focus:outline-none"
            />
            <button className="bg-[#efefef] text-white py-3 px-4 rounded-r-full transition-colors duration-300">
              <FaSearch color="#000000de"/>
            </button>
          </div>

          <div className="mt-4 h-[57%] overflow-y-auto custom-scrollbar">
            {displayBooks.length === 0 ? (
              <div className="text-center text-gray-500 mt-4">No books found</div>
            ) : (
              displayBooks.map((book, index) => (
                <div
                  key={index}
                  className={`flex items-center justify-between cursor-pointer p-1 border-b border-[#11182740] ${selectedBook?.name === book.name ? "bg-[hsl(0,0%,79.53%)]" : ""
                    }`}
                  onClick={() => handleBookClick(book)}
                >
                  <div className="w-14 h-14 bg-[#efefef] text-center rounded-md flex justify-center items-center shadow-md">
                    <img
                      src={`${process.env.REACT_APP_BACKEND_URL}/${book.image}`}
                      alt={book.name}
                      className="w-16 h-10 rounded-md m-2"
                    />
                  </div>

                  <div className="flex-1">
                    <div className="font-medium px-1 capitalize text-sm">{book.name}</div>
                  </div>

                  {activeButton === "all" &&
                    !myBooks.some((myBook) => myBook.name === book.name) && (
                      <IoAddCircleOutline
                        className="text-[#000000] text-xl"
                        size={25}
                        onClick={() => handleAddBook(book)}
                      />
                    )}

                  {/* {activeButton === "all" &&
                    myBooks.some((myBook) => myBook.name === book.name) && (
                      <img
                        src={check}
                        className="text-green-500 text-xl"
                        alt="Added"
                      />
                    )}
                  {activeButton === "my" && (
                    <MdDelete
                      className="text-gray-500 hover:text-red-500 text-xl ml-2"
                      size={25}
                      onClick={(e) => {
                        e.stopPropagation(); // Prevent click from triggering book selection
                        handleDeleteBook(book.name);
                      }}
                    />
                  )} */}

                </div>
              ))
            )}
          </div>
          {!islogin &&
            <div className="flex items-center">
              <button
                className="bg-[#15151500] border  border-[#c5c5c5] text-base py-2 px-4 rounded-full w-full  transition-colors duration-300 flex items-center justify-center
                hover:text-white hover:bg-[#1777ff]"
                onClick={() => navigate('/login')}
              >
                Sign In
                {/* <MdArrowOutward className="ml-2" /> */}
              </button>
            </div>
          }
        </div>
      )
        : null}
    </>
  );
}

export default Sidebar;
