FROM nginx:1.27-alpine

COPY src/ /usr/share/nginx/html/
COPY src/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 3000

CMD ["nginx", "-g", "daemon off;"]
