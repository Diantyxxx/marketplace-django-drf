from django.db import models


class Tag(models.Model):
    name = models.CharField(max_length=255)

    def __str__(self):
        return self.name


class Specification(models.Model):
    name = models.CharField(max_length=255)
    value = models.CharField(max_length=255)

    def __str__(self):
        return self.name


class Category(models.Model):
    title = models.CharField(max_length=255)
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='subcategories'
    )
    image = models.ImageField(
        upload_to='categories/',
        null=True, blank=True,
        verbose_name='src'
    )
    image_alt = models.CharField(max_length=255, blank=True, verbose_name='alt')
    active = models.BooleanField(default=True, verbose_name='Активен (не удален)')

    def __str__(self):
        return self.title


class Product(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    fullDescription = models.TextField(blank=True)
    price = models.DecimalField(default=0, max_digits=10, decimal_places=2)
    count = models.IntegerField(default=0)
    date = models.DateTimeField(auto_now_add=True)
    freeDelivery = models.BooleanField(default=False)
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name='products'
    )
    rating = models.DecimalField(default=0, max_digits=3, decimal_places=1)
    tags = models.ManyToManyField(Tag, related_name='products', blank=True)
    specifications = models.ManyToManyField(
        Specification,
        related_name='products',
        blank=True
    )
    sort_index = models.IntegerField(default=0, verbose_name='индекс сортировки')
    limited_edition = models.BooleanField(
        default=False,
        verbose_name='ограниченный тираж'
    )
    active = models.BooleanField(default=True, verbose_name='Активен (не удален)')

    def __str__(self):
        return self.title


class Review(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='reviews'
    )
    author = models.CharField(max_length=255)
    email = models.EmailField()
    text = models.TextField()
    rate = models.PositiveSmallIntegerField(default=5)
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Review by {self.author} for {self.product.title}'


def product_image_directory_path(instance, filename):
    return f'products/product_{instance.product.id}/{filename}'


class ProductImage(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='images'
    )
    image = models.ImageField(
        upload_to=product_image_directory_path,
        verbose_name='src'
    )
    alt = models.CharField(max_length=255, help_text='описание изображения', blank=True)

    def __str__(self):
        return f'Image for {self.product.title}'


class Sale(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='sales')
    salePrice = models.DecimalField(max_digits=10, decimal_places=2)
    dateFrom = models.DateField()
    dateTo = models.DateField()

    def __str__(self):
        return f'Sale on {self.product.title}'
