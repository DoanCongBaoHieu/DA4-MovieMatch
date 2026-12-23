'use strict';

(() => {
  const form = document.querySelector('#profile-form');
  if (!form) return;
  const name = form.elements.display_name;
  let original = name.value;
  let hasAvatar = form.dataset.hasAvatar === 'true';
  const file = document.querySelector('#avatar-file');
  const editor = document.querySelector('#avatar-editor');
  const preview = editor.querySelector('img');
  const message = document.querySelector('#profile-message');
  const save = document.querySelector('#profile-save');
  const cancel = document.querySelector('#profile-cancel');
  const remove = document.querySelector('#avatar-remove');
  const sliders = ['x','y','zoom'].map(key => document.querySelector('#avatar-' + key));
  let selected, previewURL, removed = false, pending = false;

  function refresh() {
    const dirty = name.value !== original || Boolean(selected) || removed;
    save.disabled = pending || !dirty;
    cancel.hidden = !dirty;
    remove.hidden = !hasAvatar && !selected;
    form.setAttribute('aria-busy', String(pending));
    [name, file, remove, cancel, ...sliders].forEach(control => { control.disabled = pending; });
  }

  const crop = () => sliders.map((input, index) => index === 2 ? 1 / Number(input.value) : Number(input.value));
  function draw() {
    if (!preview.naturalWidth) return;
    const [x,y,scale] = crop();
    const side = Math.min(preview.naturalWidth, preview.naturalHeight) * scale;
    const width = preview.naturalWidth / side * 100;
    const height = preview.naturalHeight / side * 100;
    Object.assign(preview.style, {width: width + '%', height: height + '%',
      left: (100 - width) * x + '%', top: (100 - height) * y + '%'});
  }

  function clearImage() {
    if (previewURL) URL.revokeObjectURL(previewURL);
    previewURL = null;
    selected = null;
    preview.removeAttribute('src');
    editor.hidden = true;
    file.value = '';
  }

  file.addEventListener('change', () => {
    const next = file.files[0];
    if (!next) return;
    clearImage();
    if (next.size > 5 * 1024 * 1024) {
      message.textContent = 'Chọn ảnh có dung lượng tối đa 5 MB.';
    } else if (next.type && !['image/jpeg', 'image/png', 'image/webp'].includes(next.type)) {
      message.textContent = 'Chỉ hỗ trợ ảnh JPG, PNG hoặc WebP.';
    } else {
      selected = next;
      removed = false;
      sliders.forEach((input, i) => { input.value = i === 2 ? 1 : .5; });
      previewURL = URL.createObjectURL(next);
      preview.src = previewURL;
      editor.hidden = false;
      message.textContent = '';
    }
    refresh();
  });
  preview.addEventListener('load', draw);
  preview.addEventListener('error', () => {
    clearImage();
    message.textContent = 'Không xem trước được ảnh. Hãy chọn ảnh JPG, PNG hoặc WebP.';
    refresh();
  });
  sliders.forEach(input => input.addEventListener('input', draw));
  name.addEventListener('input', refresh);
  remove.addEventListener('click', () => {
    clearImage();
    removed = hasAvatar;
    message.textContent = removed ? 'Ảnh đại diện sẽ được xóa khi lưu.' : '';
    refresh();
  });
  cancel.addEventListener('click', () => {
    name.value = original;
    clearImage();
    removed = false;
    message.textContent = '';
    refresh();
    name.focus();
  });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (pending || !form.reportValidity()) return;
    pending = true;
    message.textContent = 'Đang lưu thay đổi…';
    refresh();
    try {
      const csrf = form.elements.csrf.value;
      const request = selected ? {body: selected, headers: {
        'Content-Type': 'application/octet-stream', 'X-CSRF': csrf,
        'X-Profile-Name': encodeURIComponent(name.value), 'X-Avatar-Crop': crop().join(','),
      }} : {body: new URLSearchParams({display_name: name.value, csrf, remove_avatar: removed ? '1' : '0'})};
      const response = await fetch(form.action, {method: 'POST', ...request});
      const result = (response.headers.get('content-type') || '').includes('application/json') ? await response.json() : {};
      if (!response.ok || !result.saved) {
        message.textContent = typeof result.detail === 'string' ? result.detail : 'Chưa thể lưu thay đổi. Hãy thử lại.';
        return;
      }
      if (selected || removed) {
        const image = result.avatar_url ? new Image() : null;
        if (image) {
          image.alt = '';
          image.src = result.avatar_url;
          try { await image.decode(); } catch { image.hidden = true; }
        }
        document.querySelectorAll('.member-avatar').forEach(avatar => {
          avatar.querySelector('img')?.remove();
          if (image) avatar.append(image.cloneNode());
        });
        hasAvatar = Boolean(result.avatar_url);
      }
      document.querySelectorAll('[data-member-display]').forEach(element => { element.textContent = result.display_name; });
      document.querySelectorAll('.avatar-initial').forEach(element => { element.textContent = result.initial; });
      name.value = original = result.display_name;
      removed = false;
      clearImage();
      message.textContent = 'Đã lưu thay đổi.';
    } catch {
      message.textContent = 'Chưa thể lưu thay đổi. Kiểm tra kết nối rồi thử lại.';
    } finally {
      pending = false;
      refresh();
    }
  });
})();
