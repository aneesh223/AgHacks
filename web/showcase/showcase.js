// ponytail: the native disclosure handles setup; only the local service URL needs the current host.
const dispatch = new URL(location.href);
dispatch.protocol = 'http:';
dispatch.port = '8001';
dispatch.pathname = '/dispatch.html';
dispatch.search = dispatch.hash = '';
document.getElementById('dispatch-link').href = dispatch.href;
