from rest_framework import serializers


class BookSerializer(serializers.Serializer):
    uuid = serializers.UUIDField()
    id = serializers.IntegerField()
    name = serializers.CharField(source="book_name")
    author_name = serializers.CharField()
    image = serializers.SerializerMethodField()
    pdf = serializers.SerializerMethodField()

    def get_image(self, obj):
        return obj.image.url if obj.image else None

    def get_pdf(self, obj):
        return obj.pdf.url if obj.pdf else None
