from django.contrib.auth import authenticate, login, logout
from rest_framework.response import Response
from rest_framework.views import APIView 
from rest_framework import status
from app_venin_web_new1.serializers import UserSerializer
from rest_framework.authentication import SessionAuthentication

class CsrfExemptSessionAuthentication(SessionAuthentication):
    def enforce_csrf(self, request):
        return

class LoginView(APIView):
    authentication_classes = [CsrfExemptSessionAuthentication]
    
    def post(self, request):
        username = request.data.get('username', None)
        password = request.data.get('password', None)
        
        user = authenticate(username=username, password=password)

        if user:
            login(request, user)
            return Response({"message":"Inicio de sesion exitoso.",
                             "data":UserSerializer(user).data,
                             "status":"success"},status=status.HTTP_200_OK)
        
        return Response({"message":"usuario no encontrado.",
                         "status":"fail"},
                        status=status.HTTP_404_NOT_FOUND)

class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_200_OK)