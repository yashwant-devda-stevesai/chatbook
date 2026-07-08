from locust import HttpUser, TaskSet, task, between

class BookApiTasks(TaskSet):
    auth_token = None  # Placeholder for the access token

    def on_start(self):
        """
        Called when a simulated user starts executing tasks. 
        Authenticates and stores the token.
        """
        self.login()

    def login(self):
        """Authenticate using the login API and store the access token."""
        response = self.client.post(
            "/askpdf/api/auth/login/",
            json={"email": "hk@gmail.com", "password": "123"}
        )
        if response.status_code == 200:
            self.auth_token = response.json().get("access_token")
        else:
            print("Login failed: ", response.text)

    @task(1)
    def get_books(self):
        """Test the `get-books` API."""
        headers = {"Authorization": f"Bearer {self.auth_token}"} if self.auth_token else {}
        self.client.get("/askpdf/api/get-books/", headers=headers)

    @task(2)
    def search_books(self):
        """Test the `search-books` API."""
        headers = {"Authorization": f"Bearer {self.auth_token}"} if self.auth_token else {}
        params = {"search": "vardan"}
        self.client.get("/askpdf/api/search-books/", headers=headers, params=params)

    @task(1)
    def get_books_pagination(self):
        """Test the `get-books-pagination` API."""
        headers = {"Authorization": f"Bearer {self.auth_token}"} if self.auth_token else {}
        params = {"limit": 1, "offset": 2}
        self.client.get("/askpdf/api/get-books-pagination/", headers=headers, params=params)

    @task(1)
    def get_book_genres(self):
        """Test the `books/genres` API."""
        headers = {"Authorization": f"Bearer {self.auth_token}"} if self.auth_token else {}
        params = {"genres": ["Math", "Self-Help"]}
        self.client.get("/askpdf/api/books/genres/", headers=headers, params=params)

    @task(1)
    def web_search_books(self):
        """Test the `web-search-books` API."""
        params = {"search": "HCv", "genres": ["Math", "Self-Help"]}
        self.client.get("/askpdf/api/get-search-books/", params=params)


class WebsiteUser(HttpUser):
    tasks = [BookApiTasks]
    wait_time = between(1, 5)  # Simulate a delay between user actions
