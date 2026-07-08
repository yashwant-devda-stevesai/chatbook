
class BookPagination:
    def __init__(self, request, default_limit=1000, max_limit=10000):
        """
        Initialize pagination with request parameters.
        Args:
            request: The HTTP request object.
            default_limit: Default limit for pagination (increased to handle more items).
            max_limit: Maximum allowed limit for pagination (set very high to allow all items if needed).
        """
        # Get limit from request, default to default_limit, but cap at max_limit
        self.limit = min(int(request.GET.get('limit', default_limit)), max_limit)
        # Get offset from request, default to 0
        self.offset = int(request.GET.get('offset', 0))
        # Get filter from request, default to None
        self.filter = request.GET.get('filter', None)

    def paginate_queryset(self, queryset):
        """
        Apply pagination to the queryset.
        Args:
            queryset: The Django queryset to paginate.
        Returns:
            QuerySet: Paginated subset of the queryset.
        """
        print(f"Before pagination: {queryset.count()} items, Limit: {self.limit}, Offset: {self.offset}")
        # Apply offset and limit
        paginated_queryset = queryset[self.offset:self.offset + self.limit]
        print(f"After pagination: {len(paginated_queryset)} items")
        return paginated_queryset