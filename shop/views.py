from django.shortcuts import render

# Create your views here.
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from .models import Cart, CartItem, Product, Order, OrderItem
from .serializers import CartSerializer, AddCartItemSerializer


# Helper function
def get_cart_for_user(request):
    """
    Returns the cart for the current session/user. Creates a new one if none exists.
    """
    cart_id = request.session.get('cart_id')
    if cart_id:
        try:
            return Cart.objects.get(id=cart_id)
        except Cart.DoesNotExist:
            pass
    cart = Cart.objects.create(user=request.user if request.user.is_authenticated else None)
    request.session['cart_id'] = cart.id
    return cart


class CartView(APIView):
    def get(self, request):
        cart = get_cart_for_user(request)
        serializer = CartSerializer(cart)
        return Response(serializer.data)

    def post(self, request):
        # add/update item
        serializer = AddCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product_id = serializer.validated_data['product_id']
        quantity = serializer.validated_data['quantity']

        cart = get_cart_for_user(request)
        product = get_object_or_404(Product, id=product_id)
        item, created = CartItem.objects.get_or_create(cart=cart, product=product)
        item.quantity = quantity
        item.save()

        return Response({'status': 'ok'})

    def delete(self, request):
        # remove item: expects product_id
        product_id = request.data.get('product_id')
        cart = get_cart_for_user(request)
        CartItem.objects.filter(cart=cart, product_id=product_id).delete()
        return Response({'status': 'deleted'})


@api_view(['POST'])
def checkout(request):
    cart = get_cart_for_user(request)
    if cart.items.count() == 0:
        return Response({'error': 'cart is empty'}, status=status.HTTP_400_BAD_REQUEST)

    total = 0
    for item in cart.items.all():
        total += item.quantity * item.product.price

    order = Order.objects.create(
        user=request.user if request.user.is_authenticated else None,
        total=total,
        paid=False  # mark unpaid until payment confirmation
    )

    for item in cart.items.all():
        OrderItem.objects.create(
            order=order,
            product=item.product,
            quantity=item.quantity,
            price=item.product.price
        )

    # clear cart
    cart.items.all().delete()

    # For payments: you'll return order.id and amount for frontend to call payment gateway
    return Response({'order_id': order.id, 'amount': float(total)})
from rest_framework import viewsets
from .models import Product
from .serializers import ProductSerializer

class ProductViewSet(viewsets.ModelViewSet):
    """
    CRUD operations for Product model
    """
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
