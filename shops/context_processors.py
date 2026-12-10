def cart(request):
    data = request.session.get('cart', {})
    return {'cart_count': sum(data.values())}